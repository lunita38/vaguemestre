"""Le facteur : lit les nouveaux mails et range chaque colis au bon endroit."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.script import Script, async_validate_actions_config
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import const as c
from .gmail import DossierIntrouvable, ErreurGmail, Gmail, IdentifiantsRefuses
from .groupes import Groupes, nom_de_ligne
from .lecture import DISPO, LIVRE, Lecture, lire, ouvrir
from .transporteurs import TRANSPORTEURS

_LOGGER = logging.getLogger(__name__)
_VIDES = (None, "", STATE_UNAVAILABLE, STATE_UNKNOWN)
_AU_RELAIS = re.compile(r"(vous attend |est disponible ).{0,50}(relais|retrait|consigne|locker)", re.IGNORECASE)
_REMIS = re.compile(r"vous a (bien )?[ée]t[ée] (remis|livr[ée]|distribu[ée]|d[ée]livr[ée])", re.IGNORECASE)
_LIGNE_AUTO = re.compile(
    r"^[🏠📍] (.* )?(" + "|".join(re.escape(t.nom) for t in TRANSPORTEURS.values()) + r") (?P<numero>[A-Z0-9]+)$"
)


def memoire_vide() -> dict[str, Any]:
    return {
        "traites": {},  # identifiant Gmail → jour de lecture
        "essais": {},  # identifiant Gmail → nombre d'échecs
        "comptes_lus": [],  # adresses déjà lues : la toute première lecture n'agit jamais
        "importe": False,  # anciennes entrées reprises
        "fusions": [],
        "commandes": [],
        "pickup": {},  # numéro → jour du mail « disponible »
        "comptes": [],  # numéros déjà ajoutés au compteur
        "non_reconnus": [],
        "journal": [],
    }


class Vaguemestre(DataUpdateCoordinator[datetime]):
    """Sa donnée est l'heure de la dernière lecture réussie ; le reste est dans `memoire`."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        minutes = int(entry.options.get(c.CONF_INTERVALLE, c.DEFAUT_INTERVALLE))
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=c.DOMAIN, update_interval=timedelta(minutes=minutes)
        )
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{c.DOMAIN}.{entry.entry_id}")
        self.memoire = memoire_vide()
        self.etats: dict[str, str] = {}  # adresse → résultat de la dernière lecture
        self._relire = 0
        self._notification: Script | None = None
        self._verrou_entretien = asyncio.Lock()
        self._entretien = Debouncer(hass, _LOGGER, cooldown=10, immediate=False, function=self.async_entretenir)

    # --- Réglages ---------------------------------------------------------------------------

    @property
    def observation(self) -> bool:
        return bool(self.config_entry.options.get(c.CONF_OBSERVATION, True))

    @property
    def liste(self) -> str | None:
        return self.config_entry.options.get(c.CONF_LISTE) or None

    @property
    def compteur(self) -> str | None:
        return self.config_entry.options.get(c.CONF_COMPTEUR) or None

    @property
    def transporteurs(self) -> list[str]:
        ignores = self.config_entry.options.get(c.CONF_IGNORES) or []
        return [cle for cle in TRANSPORTEURS if cle not in ignores]

    @property
    def comptes(self) -> dict[str, str]:
        """Adresse → mot de passe : le compte de départ, puis ceux ajoutés ensuite."""
        ajoutes = [s.data for s in self.config_entry.subentries.values() if s.subentry_type == c.SOUS_ENTREE_COMPTE]
        return {d[CONF_USERNAME]: d[CONF_PASSWORD] for d in (self.config_entry.data, *ajoutes)}

    def _jour(self, avant: int = 0) -> str:
        return (dt_util.now() - timedelta(days=avant)).date().isoformat()

    @property
    def groupes(self) -> Groupes:
        return Groupes(self.memoire["fusions"], self.memoire["commandes"], self._jour())

    # --- Démarrage --------------------------------------------------------------------------

    async def async_demarrer(self) -> None:
        self.memoire = memoire_vide() | (await self._store.async_load() or {})
        if self.memoire.pop("historique_lu", False):  # mémoire de la 0.1.0, à une seule adresse
            self.memoire["comptes_lus"].append(self.config_entry.data[CONF_USERNAME])
        self.memoire["comptes_lus"] = [a for a in self.memoire["comptes_lus"] if a in self.comptes]
        await self._preparer_notification()
        if not self.observation and not self.memoire["importe"]:
            await self.async_importer()
        surveilles = [c.A_RETIRER, c.LIVRES, c.ENTRANTS, *filter(None, [self.liste])]
        self.config_entry.async_on_unload(
            async_track_state_change_event(self.hass, surveilles, self._quelque_chose_a_change)
        )
        self.config_entry.async_on_unload(self._entretien.async_shutdown)

    async def _preparer_notification(self) -> None:
        actions = self.config_entry.options.get(c.CONF_NOTIFICATION)
        if not actions:
            return
        try:
            valides = await async_validate_actions_config(self.hass, cv.SCRIPT_SCHEMA(actions))
        except (vol.Invalid, HomeAssistantError) as err:
            _LOGGER.error("Notification mal réglée, elle ne sera pas envoyée : %s", err)
            return
        self._notification = Script(
            self.hass, valides, "Notification", c.DOMAIN, script_mode="queued", max_runs=20, logger=_LOGGER
        )

    @callback
    def _quelque_chose_a_change(self, _event) -> None:
        self._entretien.async_schedule_call()

    async def async_enregistrer(self) -> None:
        await self._store.async_save(self.memoire)
        self.async_update_listeners()

    async def async_oublier(self) -> None:
        await self._store.async_remove()

    # --- Ce que Home Assistant sait déjà ----------------------------------------------------

    def _pret(self) -> bool:
        etats = [self.hass.states.get(e) for e in (c.ENTRANTS, c.LIVRES)]
        return self.hass.is_running and all(e and e.state not in _VIDES for e in etats)

    def _numeros(self, *capteurs: str) -> list[str]:
        trouves: list[str] = []
        for capteur in capteurs:
            etat = self.hass.states.get(capteur)
            for colis in (etat.attributes.get("parcels") or []) if etat else []:
                if colis.get("barcode"):
                    trouves.append(str(colis["barcode"]))
        return list(dict.fromkeys(trouves))

    def _selon_texte(self, motif: re.Pattern[str]) -> list[str]:
        """Colis dont seul le texte dit où ils en sont : Colis Privé garde « problème » après un échec."""
        etat = self.hass.states.get(c.ENTRANTS)
        return [
            str(colis["barcode"])
            for colis in (etat.attributes.get("parcels") or [] if etat else [])
            if colis.get("barcode")
            and colis.get("status") not in ("delivered", "returning", "returned")
            and motif.search(colis.get("raw_status") or "")
        ]

    def suivis(self) -> set[str]:
        return set(self._numeros(c.ENTRANTS, c.LIVRES, c.SORTANTS, c.SORTANTS_LIVRES, c.A_RETIRER, c.VERS_RELAIS))

    async def _lignes(self) -> list[dict[str, Any]]:
        """Toutes les lignes de la liste « Colis sans suivi », cochées comprises."""
        if not self.liste or not self.hass.states.get(self.liste):
            return []
        rep = await self.hass.services.async_call(
            "todo",
            "get_items",
            {"entity_id": self.liste, "status": ["needs_action", "completed"]},
            blocking=True,
            return_response=True,
        )
        return list((rep or {}).get(self.liste, {}).get("items", []))

    async def _todo(self, action: str, **donnees: Any) -> None:
        await self.hass.services.async_call("todo", action, {"entity_id": self.liste, **donnees}, blocking=True)

    # --- Lecture des mails ------------------------------------------------------------------

    async def async_relire(self, jours: int) -> None:
        """Relit les mails des derniers jours, même déjà traités."""
        self._relire = jours
        await self.async_refresh()

    async def _async_update_data(self) -> datetime | None:
        if not self._pret():
            _LOGGER.debug("Parcel Aggregator n'est pas prêt : lecture remise à la prochaine fois")
            return self.data
        mails: set[str] = set()
        erreurs: dict[str, str] = {}
        for adresse, mdp in self.comptes.items():
            # Un compte en panne n'empêche pas de lire les autres.
            try:
                mails |= await self._lire_un_compte(adresse, mdp)
            except IdentifiantsRefuses:
                erreurs[adresse] = "Gmail refuse le mot de passe d'application"
                self.config_entry.async_start_reauth(self.hass, data={CONF_USERNAME: adresse})
            except DossierIntrouvable:
                erreurs[adresse] = (
                    "le dossier « Tous les messages » n'est pas visible : dans Gmail, Paramètres > Libellés, "
                    "coche « Afficher dans IMAP »"
                )
            except ErreurGmail as err:
                erreurs[adresse] = f"Gmail ne répond pas ({err})"
        self._relire = 0
        self._signaler(erreurs)
        if len(erreurs) == len(self.comptes):
            raise UpdateFailed(" ; ".join(dict.fromkeys(erreurs.values())))
        if not erreurs:
            await self._oublier_vieux_mails(mails)
        return dt_util.utcnow()

    def _signaler(self, erreurs: dict[str, str]) -> None:
        etats = {adresse: erreurs.get(adresse, "ok") for adresse in self.comptes}
        for rang, (adresse, etat) in enumerate(etats.items(), 1):
            if etat != "ok" and self.etats.get(adresse) != etat:
                _LOGGER.warning("Adresse n° %s non lue : %s", rang, etat)
        self.etats = etats

    async def _oublier_vieux_mails(self, mails: set[str]) -> None:
        limite = self._jour(c.JOURS_DE_MAILS * 3)
        perimes = [i for i, jour in self.memoire["traites"].items() if jour < limite and i not in mails]
        for ident in perimes:
            del self.memoire["traites"][ident]
        if perimes:
            await self.async_enregistrer()

    async def _lire_un_compte(self, adresse: str, mdp: str) -> set[str]:
        """Lit les nouveaux mails d'une adresse et renvoie tous ceux qui y sont encore."""
        domaines = {d for t in self.transporteurs for d in TRANSPORTEURS[t].recherche}
        async with Gmail(adresse, mdp) as gmail:
            if self._relire:
                for ident in await gmail.chercher(domaines, self._relire):
                    self.memoire["traites"].pop(ident, None)
            mails = await gmail.chercher(domaines, c.JOURS_DE_MAILS)
            historique = adresse not in self.memoire["comptes_lus"]
            for ident, uid in mails.items():
                if ident not in self.memoire["traites"]:
                    await self._traiter(gmail, ident, uid, historique)
        if historique:
            self.memoire["comptes_lus"].append(adresse)
            await self.async_enregistrer()
        return set(mails)

    async def _traiter(self, gmail: Gmail, ident: str, uid: str, historique: bool) -> None:
        mail = ouvrir(await gmail.lire(uid))
        lecture = lire(mail, self.transporteurs)
        try:
            decision = await self._ranger_colis(lecture, historique) if lecture.ok else lecture.raison
        except (HomeAssistantError, vol.Invalid) as err:
            essais = self.memoire["essais"].get(ident, 0) + 1
            _LOGGER.warning("Colis non rangé (essai %s sur %s) : %s", essais, c.ESSAIS_MAX, err)
            if essais < c.ESSAIS_MAX:
                self.memoire["essais"][ident] = essais
                return
            decision = "echec"
        self.memoire["essais"].pop(ident, None)
        self.memoire["traites"][ident] = self._jour()
        if lecture.raison == "sans_numero" or decision == "echec":
            self._noter("non_reconnus", 20, sujet=mail.sujet[:120], transporteur=lecture.transporteur)
        if lecture.ok:
            self._noter(
                "journal",
                50,
                transporteur=lecture.transporteur,
                numeros=lecture.numeros,
                nom=lecture.nom,
                etat=lecture.etat,
                decision=decision,
            )
            if not historique and not self.observation and decision != "echec":
                await self._ranger_mail(gmail, uid)
        # Enregistré à chaque mail : un redémarrage au milieu ne refait pas les précédents.
        await self.async_enregistrer()

    def _noter(self, cahier: str, garder: int, **ligne: Any) -> None:
        self.memoire[cahier] = [{"quand": dt_util.utcnow().isoformat(), **ligne}, *self.memoire[cahier]][:garder]

    async def _ranger_mail(self, gmail: Gmail, uid: str) -> None:
        apres = self.config_entry.options.get(c.CONF_APRES_LECTURE, c.APRES_ARCHIVER)
        if apres == c.APRES_RIEN:
            return
        etiquette = self.config_entry.options.get(c.CONF_ETIQUETTE) or c.DEFAUT_ETIQUETTE
        try:
            await gmail.ranger(uid, etiquette, archiver=apres == c.APRES_ARCHIVER)
        except ErreurGmail as err:
            _LOGGER.warning("Colis rangé, mais le mail n'a pas pu être étiqueté : %s", err)

    # --- Rangement d'un colis ---------------------------------------------------------------

    async def _ranger_colis(self, lu: Lecture, historique: bool) -> str:
        """Applique ce qu'un mail nous apprend, et dit en un mot ce qui a été fait."""
        agir = not (historique or self.observation)
        lignes = await self._lignes()
        suivis = self.suivis()
        nouveaux = [
            n
            for n in lu.numeros
            if lu.etat != LIVRE and n not in suivis and not any(n in ligne["summary"] for ligne in lignes)
        ]
        if not agir:
            return "a_ajouter" if nouveaux else "deja_connu"
        self._memoriser_pickup(lu)
        await self._mettre_a_jour_lignes(lu, lignes)
        if not nouveaux:
            return "mis_a_jour"
        sans_suivi = await self.async_suivre(lu.transporteur, nouveaux, lu.nom, lu.etat == DISPO)
        await self._prevenir(lu, nouveaux, sans_suivi)
        return "sans_suivi" if sans_suivi else "suivi"

    def _memoriser_pickup(self, lu: Lecture) -> None:
        if lu.etat not in (DISPO, LIVRE):
            return
        livres = [*self._numeros(c.LIVRES, c.SORTANTS_LIVRES), *self._selon_texte(_REMIS)]
        for n in lu.numeros:
            self.memoire["pickup"].pop(n, None)
            if lu.etat == DISPO and n not in livres:
                self.memoire["pickup"][n] = self._jour()
        self._entretien.async_schedule_call()

    async def _mettre_a_jour_lignes(self, lu: Lecture, lignes: list[dict[str, Any]]) -> None:
        for ligne in lignes:
            texte = ligne["summary"]
            if ligne["status"] != "needs_action" or not any(n in texte for n in lu.numeros):
                continue
            if lu.etat == LIVRE:
                await self._todo("update_item", item=ligne["uid"], status="completed")
            elif lu.etat == DISPO and "📍" not in texte:
                await self._todo("update_item", item=ligne["uid"], rename=f"📍 {texte.replace('🏠', '').strip()}")

    async def async_suivre(self, cle: str, numeros: list[str], nom: str = "", pickup: bool = False) -> list[str]:
        """Suit des colis chez leur transporteur ; renvoie ceux rangés dans « Colis sans suivi »."""
        restants = list(numeros)
        if self.hass.services.has_service(cle, "track_parcel"):
            demandes = []
            for n in numeros:
                donnees = {"tracking_code": n} | ({"contents": nom} if nom else {})
                try:
                    await self.hass.services.async_call(cle, "track_parcel", donnees, blocking=True)
                    demandes.append(n)
                except (HomeAssistantError, vol.Invalid) as err:
                    _LOGGER.info("Suivi refusé par %s : %s", cle, err)
            await self._attendre_suivis(demandes)
            suivis = self.suivis()
            restants = [n for n in numeros if n not in suivis]
        if restants and not self.liste:
            raise HomeAssistantError("aucune liste réglée pour les colis sans suivi")
        marque = TRANSPORTEURS[cle].nom if cle in TRANSPORTEURS else cle
        for n in restants:
            await self._todo("add_item", item=" ".join(filter(None, ["📍" if pickup else "🏠", nom, marque, n])))
        return restants

    async def _attendre_suivis(self, numeros: list[str]) -> None:
        for _ in range(c.ATTENTE_SUIVI // 2):
            if self.suivis().issuperset(numeros):
                return
            await asyncio.sleep(2)

    async def _prevenir(self, lu: Lecture, nouveaux: list[str], sans_suivi: list[str]) -> None:
        marque = TRANSPORTEURS[lu.transporteur].nom
        morceaux = [lu.nom, marque, ", ".join(nouveaux), "disponible au relais" if lu.etat == DISPO else ""]
        morceaux.append("rangé dans Colis sans suivi" if sans_suivi else "suivi activé")
        variables = {
            "titre": "📦 Nouveau colis" if len(nouveaux) == 1 else f"📦 {len(nouveaux)} nouveaux colis",
            "message": " · ".join(filter(None, morceaux)),
            "transporteur": marque,
            "numeros": nouveaux,
            "nom": lu.nom,
            "disponible": lu.etat == DISPO,
            "sans_suivi": sans_suivi,
        }
        self.hass.bus.async_fire(c.EVENT_COLIS_AJOUTE, variables)
        if self._notification:
            # En tâche de fond : une notification qui attend une réponse ne bloque pas la suite.
            self.config_entry.async_create_background_task(
                self.hass, self._notification.async_run(variables, Context()), f"{c.DOMAIN}_notification"
            )

    # --- Entretien : liste, compteur et groupes ---------------------------------------------

    async def async_entretenir(self) -> None:
        if not self._pret():
            return
        async with self._verrou_entretien:
            change = self.groupes.entretenir(self.suivis(), self._jour(c.JOURS_GROUPES))
            if not self.observation:
                try:
                    lignes = await self._lignes()
                    await self._retirer_lignes_suivies(lignes)
                    change |= await self._ajuster_compteur(lignes)
                except (HomeAssistantError, vol.Invalid) as err:
                    _LOGGER.warning("Liste ou compteur non mis à jour : %s", err)
            if change:
                await self.async_enregistrer()

    async def _retirer_lignes_suivies(self, lignes: list[dict[str, Any]]) -> None:
        """Le suivi a démarré : la ligne ajoutée en attendant ne sert plus."""
        suivis = self._numeros(c.ENTRANTS, c.LIVRES)
        for ligne in lignes:
            m = _LIGNE_AUTO.match(ligne["summary"])
            if m and ligne["status"] == "needs_action" and m["numero"] in suivis:
                await self._todo("remove_item", item=ligne["uid"])

    async def _ajuster_compteur(self, lignes: list[dict[str, Any]]) -> bool:
        """+1 quand un colis commence à attendre, −1 quand il est retiré, jamais sous le capteur.

        Les + et − faits à la main sont gardés : on ajoute un écart, on ne recalcule pas tout.
        """
        capteur = self.hass.states.get(c.A_RETIRER)
        compteur = self.hass.states.get(self.compteur) if self.compteur else None
        if not capteur or capteur.state in _VIDES or not compteur or compteur.state in _VIDES:
            return False
        livres = [*self._numeros(c.LIVRES), *self._selon_texte(_REMIS)]
        coches = " ".join(ligne["summary"] for ligne in lignes if ligne["status"] == "completed")
        limite = self._jour(c.JOURS_PICKUP)
        pickup = {
            n: jour
            for n, jour in self.memoire["pickup"].items()
            if n not in livres and n not in coches and jour >= limite
        }
        a_retirer = [*self._numeros(c.A_RETIRER), *self._selon_texte(_AU_RELAIS)]
        attendus = list(dict.fromkeys([*a_retirer, *pickup]))
        avant = self.memoire["comptes"]
        ecart = len(set(attendus) - set(avant)) - len(set(avant) - set(attendus))
        surs = set(attendus) & set(self._numeros(c.A_RETIRER, c.ENTRANTS))
        actuel = int(float(compteur.state))
        cible = max(actuel + ecart, len(surs), int(float(capteur.state)))
        if cible != actuel:
            await self.hass.services.async_call(
                "counter", "set_value", {"entity_id": self.compteur, "value": cible}, blocking=True
            )
        change = pickup != self.memoire["pickup"] or attendus != avant
        self.memoire["pickup"], self.memoire["comptes"] = pickup, attendus
        return change

    # --- Actions demandées par la carte -----------------------------------------------------

    async def async_fusionner_ligne(self, ligne: str, numero: str) -> None:
        """Donne le nom d'une ligne « sans suivi » à un colis suivi, puis retire la ligne."""
        if not any(x["summary"] == ligne for x in await self._lignes()):
            raise ServiceValidationError(f"« {ligne} » n'est plus dans la liste")
        self.groupes.nommer(nom_de_ligne(ligne), numero)
        await self.async_enregistrer()
        await self._todo("remove_item", item=ligne)

    async def async_importer(self) -> None:
        """Reprend les entrées de l'ancien système, sans rien y changer."""

        def lire_entrees(base: str) -> str:
            etats = [self.hass.states.get(f"input_text.colis_{base}{s}") for s in ("", "_2", "_3", "_4", "_5")]
            return ";".join(e.state for e in etats if e and e.state not in _VIDES)

        self.groupes.importer(lire_entrees("fusions"), lire_entrees("commandes"))
        for bloc in lire_entrees("pickup_mails").split(";"):
            numero, _, jour = bloc.partition("@")
            if numero and len(jour) == 6 and jour.isdigit():
                self.memoire["pickup"][numero] = f"20{jour[:2]}-{jour[2:4]}-{jour[4:]}"
        connus = [n for n in lire_entrees("pickup_connus").split(";") if n]
        self.memoire["comptes"] = list(dict.fromkeys(self.memoire["comptes"] + connus))
        self.memoire["importe"] = not self.observation
        await self.async_enregistrer()
