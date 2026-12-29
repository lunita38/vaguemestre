"""De bout en bout, avec un faux Gmail et de fausses intégrations de transporteurs."""

import pytest
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.core import SupportsResponse
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vaguemestre import const as c
from custom_components.vaguemestre import coordinator as module
from custom_components.vaguemestre.gmail import utf7
from custom_components.vaguemestre.transporteurs import TRANSPORTEURS

AG = c.AGREGATEUR
COLISSIMO = "noreply@notif-colissimo-laposte.info"
OPTIONS = {
    c.CONF_OBSERVATION: False,
    c.CONF_INTERVALLE: 2,
    c.CONF_APRES_LECTURE: c.APRES_ARCHIVER,
    c.CONF_ETIQUETTE: "Colis",
    c.CONF_LISTE: "todo.colis",
    c.CONF_COMPTEUR: "counter.colis_en_pickup",
}


class Maison:
    """Imite la liste, le compteur, La Poste et Parcel Aggregator."""

    def __init__(self, hass):
        self.hass, self.lignes, self.suivis, self.refuse = hass, [], [], False
        for k in ("incoming_parcels", "delivered_parcels", "awaiting_pickup"):
            self.capteur(k, [])
        hass.states.async_set("todo.colis", "0")
        hass.states.async_set("counter.colis_en_pickup", "0")
        reg = hass.services.async_register
        reg("laposte", "track_parcel", self._suivre)
        reg("todo", "get_items", self._lire, supports_response=SupportsResponse.ONLY)
        reg("todo", "add_item", self._ajouter)
        reg("todo", "update_item", self._modifier)
        reg("todo", "remove_item", self._retirer)
        reg("counter", "set_value", self._compter)

    def capteur(self, k, numeros):
        self.hass.states.async_set(AG + k, str(len(numeros)), {"parcels": [{"barcode": n} for n in numeros]})

    @property
    def compteur(self):
        return self.hass.states.get("counter.colis_en_pickup").state

    async def _suivre(self, call):
        if self.refuse:
            raise HomeAssistantError("404")
        self.suivis.append(dict(call.data))
        self.capteur("incoming_parcels", [s["tracking_code"] for s in self.suivis])

    async def _lire(self, call):
        return {"todo.colis": {"items": [dict(x) for x in self.lignes if x["status"] in call.data["status"]]}}

    async def _ajouter(self, call):
        self.lignes.append({"uid": f"u{len(self.lignes)}", "summary": call.data["item"], "status": "needs_action"})

    def _ligne(self, item):
        return next(x for x in self.lignes if item in (x["uid"], x["summary"]))

    async def _modifier(self, call):
        ligne = self._ligne(call.data["item"])
        ligne["summary"] = call.data.get("rename", ligne["summary"])
        ligne["status"] = call.data.get("status", ligne["status"])

    async def _retirer(self, call):
        self.lignes.remove(self._ligne(call.data["item"]))

    async def _compter(self, call):
        self.hass.states.async_set("counter.colis_en_pickup", str(call.data["value"]))


@pytest.fixture
def maison(hass, monkeypatch):
    monkeypatch.setattr(c, "ATTENTE_SUIVI", 0)
    return Maison(hass)


async def installer(hass, **options):
    entry = MockConfigEntry(
        domain=c.DOMAIN, data={"username": "test@example.com", "password": "abcd abcd abcd abcd"}, options=OPTIONS | options
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry.runtime_data


async def test_premiere_lecture_n_agit_jamais(hass, faux_gmail, maison):
    mail = faux_gmail.recevoir(COLISSIMO, "Votre colis est en route", "Colis 6A12345678901")
    f = await installer(hass)
    assert f.last_update_success
    assert maison.suivis == [] and maison.lignes == []
    assert mail["etiquettes"] == {r"\Inbox"} and not mail["lu"]
    assert f.memoire["journal"][0]["decision"] == "a_ajouter"


async def test_deux_mails_en_meme_temps(hass, faux_gmail, maison):
    f = await installer(hass)
    evenements = []
    hass.bus.async_listen(c.EVENT_COLIS_AJOUTE, evenements.append)
    un = faux_gmail.recevoir(COLISSIMO, "Votre colis BOUTIQUE est en route", "Colis 6A12345678901")
    deux = faux_gmail.recevoir("no-reply@gofo.com", "Votre colis GFFR12345678901234", "En route")
    autre = faux_gmail.recevoir("ami@example.com", "Coucou", "6A12345678909")
    await f.async_refresh()
    await hass.async_block_till_done()
    assert maison.suivis == [{"tracking_code": "6A12345678901", "contents": "BOUTIQUE"}]
    assert [x["summary"] for x in maison.lignes] == ["🏠 GOFO GFFR12345678901234"]
    for mail in (un, deux):
        assert mail["etiquettes"] == {"Colis"} and mail["lu"]
    assert autre["etiquettes"] == {r"\Inbox"} and not autre["lu"]
    assert [e.data["message"] for e in evenements] == [
        "BOUTIQUE · La Poste · 6A12345678901 · suivi activé",
        "GOFO · GFFR12345678901234 · rangé dans Colis sans suivi",
    ]
    # Une seconde lecture ne refait rien.
    await f.async_refresh()
    assert len(maison.suivis) == 1 and len(maison.lignes) == 1


async def test_observation(hass, faux_gmail, maison):
    f = await installer(hass, observation=True)
    mail = faux_gmail.recevoir(COLISSIMO, "Votre colis est disponible", "Colis 6A12345678901")
    await f.async_refresh()
    await f.async_entretenir()
    assert maison.suivis == [] and maison.lignes == [] and maison.compteur == "0"
    assert mail["etiquettes"] == {r"\Inbox"} and not mail["lu"]
    assert f.memoire["journal"][0]["decision"] == "a_ajouter"
    assert hass.states.get("sensor.vaguemestre_groups").attributes["observation"] is True


async def test_refus_puis_suivi_demarre(hass, faux_gmail, maison):
    f = await installer(hass)
    maison.refuse = True
    faux_gmail.recevoir(COLISSIMO, "Votre colis BOUTIQUE est en route", "Colis 6A12345678901")
    await f.async_refresh()
    assert [x["summary"] for x in maison.lignes] == ["🏠 BOUTIQUE La Poste 6A12345678901"]
    maison.lignes.append({"uid": "manuel", "summary": "🏠 Cadeau", "status": "needs_action"})
    maison.capteur("incoming_parcels", ["6A12345678901"])
    await f.async_entretenir()
    assert [x["summary"] for x in maison.lignes] == ["🏠 Cadeau"]


async def test_relais_de_bout_en_bout(hass, faux_gmail, maison):
    f = await installer(hass)
    gofo = "GFFR12345678901234"
    faux_gmail.recevoir("a@gofo.com", f"Votre colis {gofo}", "En route")
    await f.async_refresh()
    faux_gmail.recevoir("a@gofo.com", f"Votre colis {gofo}", "Il est disponible au relais")
    await f.async_refresh()
    await f.async_entretenir()
    assert maison.lignes[0]["summary"] == f"📍 GOFO {gofo}" and maison.compteur == "1"
    # Un + fait à la main est gardé.
    hass.states.async_set("counter.colis_en_pickup", "2")
    await f.async_entretenir()
    assert maison.compteur == "2"
    faux_gmail.recevoir("a@gofo.com", f"Votre colis {gofo} livré", "Merci")
    await f.async_refresh()
    await f.async_entretenir()
    assert maison.lignes[0]["status"] == "completed" and maison.compteur == "1"


async def test_compteur_jamais_sous_le_capteur(hass, faux_gmail, maison):
    f = await installer(hass)
    maison.capteur("awaiting_pickup", ["A1", "A2"])
    await f.async_entretenir()
    assert maison.compteur == "2"
    hass.states.async_set("counter.colis_en_pickup", "0")
    await f.async_entretenir()
    assert maison.compteur == "2"


async def test_compteur_colis_redirige_vers_un_relais(hass, faux_gmail, maison):
    """Après des échecs, Colis Privé garde le statut « problème » : seul son texte parle du relais."""
    f = await installer(hass)

    def annoncer(texte):
        colis = {"barcode": "Q1", "status": "problem", "raw_status": texte}
        hass.states.async_set(AG + "incoming_parcels", "1", {"parcels": [colis]})

    annoncer("Votre colis va être livré dans un autre relais.")
    await f.async_entretenir()
    assert maison.compteur == "0"
    annoncer("Votre colis vous attend au relais")
    await f.async_entretenir()
    await f.async_entretenir()
    assert maison.compteur == "1"
    f.memoire["pickup"]["Q1"] = f._jour()
    annoncer("Votre colis vous a été remis au relais")
    await f.async_entretenir()
    assert maison.compteur == "0"


async def test_etiquette_refusee_ne_perd_pas_le_colis(hass, faux_gmail, maison):
    f = await installer(hass)
    faux_gmail.sans_etiquette = True
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    await f.async_refresh()
    await f.async_refresh()
    assert len(maison.suivis) == 1 and f.last_update_success


async def test_mail_non_reconnu_et_relecture(hass, faux_gmail, maison):
    f = await installer(hass)
    faux_gmail.recevoir(COLISSIMO, "Nouveau modèle", "Aucun numéro lisible")
    await f.async_refresh()
    assert hass.states.get("sensor.vaguemestre_unrecognised_emails").state == "1"
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    f.memoire["traites"][faux_gmail.mails[-1]["id"]] = "2026-12-26"
    await f.async_refresh()
    assert maison.suivis == []
    await hass.services.async_call(c.DOMAIN, "relire", {"jours": 2}, blocking=True)
    assert len(maison.suivis) == 1


async def test_agregateur_absent_on_attend(hass, faux_gmail, maison):
    f = await installer(hass)
    hass.states.async_set(c.ENTRANTS, "unavailable")
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    await f.async_refresh()
    assert maison.suivis == [] and faux_gmail.mails[0]["id"] not in f.memoire["traites"]
    maison.capteur("incoming_parcels", [])
    await f.async_refresh()
    assert len(maison.suivis) == 1


async def test_notification(hass, faux_gmail, maison):
    recues = []
    hass.services.async_register("notify", "tel", lambda call: recues.append(dict(call.data)))
    actions = [{"action": "notify.tel", "data": {"title": "{{ titre }}", "message": "{{ message }}"}}]
    f = await installer(hass, notification=actions)
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    await f.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert recues == [{"title": "📦 Nouveau colis", "message": "La Poste · 6A12345678901 · suivi activé"}]


async def test_actions_de_la_carte(hass, faux_gmail, maison):
    f = await installer(hass)

    async def agir(action, **d):
        await hass.services.async_call(c.DOMAIN, action, d, blocking=True)

    def attrs():
        return hass.states.get("sensor.vaguemestre_groups").attributes

    await agir("fusionner", numeros=["A", "B"])
    await agir("regrouper", nom="Casque", numeros=["A", "C"])
    assert attrs()["fusions"] == [["A", "B"]]
    assert attrs()["commandes"] == [{"nom": "Casque", "numeros": ["A", "C"]}]
    await agir("separer", numero="A")
    await agir("detacher", numero="C")
    maison.lignes.append({"uid": "x", "summary": "🏠 Souris", "status": "needs_action"})
    await agir("fusionner_ligne", ligne="🏠 Souris", numero="A")
    assert maison.lignes == [] and attrs()["commandes"] == [{"nom": "Casque + Souris", "numeros": ["A"]}]
    with pytest.raises(ServiceValidationError):
        await agir("fusionner_ligne", ligne="🏠 Souris", numero="A")
    # Tout est retrouvé après un redémarrage.
    entry = f.config_entry
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.memoire["commandes"][0]["nom"] == "Casque + Souris"


async def test_import_a_la_bascule(hass, faux_gmail, maison):
    hass.states.async_set("input_text.colis_fusions", "A+B")
    hass.states.async_set("input_text.colis_commandes_2", "Casque=C,D")
    hass.states.async_set("input_text.colis_commandes", "unknown")
    hass.states.async_set("input_text.colis_pickup_mails", "P1@991225")
    hass.states.async_set("input_text.colis_pickup_connus", "P1")
    hass.states.async_set("counter.colis_en_pickup", "1")
    f = await installer(hass, observation=True)
    assert f.memoire["fusions"] == []
    hass.config_entries.async_update_entry(f.config_entry, options=OPTIONS)
    await hass.async_block_till_done(wait_background_tasks=True)
    f = f.config_entry.runtime_data
    assert f.memoire["fusions"][0]["numeros"] == ["A", "B"]
    assert f.memoire["commandes"][0]["nom"] == "Casque"
    assert f.memoire["pickup"] == {"P1": "2099-12-25"}
    await f.async_entretenir()
    assert maison.compteur == "1"


async def test_mot_de_passe_refuse_demande_le_nouveau(hass, faux_gmail, maison):
    f = await installer(hass)
    faux_gmail.mdp = "nouveau"
    await f.async_refresh()
    await hass.async_block_till_done()
    flux = hass.config_entries.flow.async_progress()
    assert flux[0]["context"]["source"] == "reauth"
    r = await hass.config_entries.flow.async_configure(flux[0]["flow_id"], {"password": "faux"})
    assert r["errors"] == {"base": "invalid_auth"}
    r = await hass.config_entries.flow.async_configure(flux[0]["flow_id"], {"password": "nou veau"})
    assert r["reason"] == "reauth_successful"
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_formulaires(hass, faux_gmail, maison):
    r = await hass.config_entries.flow.async_init(c.DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "test@example.com", "password": "non"})
    assert r["errors"] == {"base": "invalid_auth"}
    faux_gmail.tous_visible = False
    compte = {"username": "test@example.com", "password": "abcd abcd abcd abcd"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], compte)
    assert r["errors"] == {"base": "dossier"}
    faux_gmail.tous_visible = True
    r = await hass.config_entries.flow.async_configure(r["flow_id"], compte)
    assert r["step_id"] == "reglages"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"liste": "todo.colis", "notification": [{"n": "importe quoi"}]})
    assert r["errors"] == {"notification": "notification_invalide"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"liste": "todo.colis"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["options"]["observation"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    r = await hass.config_entries.options.async_init(r["result"].entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], OPTIONS | {"transporteurs_ignores": list(TRANSPORTEURS)})
    assert r["errors"] == {"transporteurs_ignores": "aucun_transporteur"}
    r = await hass.config_entries.options.async_configure(r["flow_id"], OPTIONS)
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)


AUTRE = {"username": "autre@example.com", "password": "efgh efgh efgh efgh"}


async def ajouter_adresse(hass, entry, compte=AUTRE):
    r = await hass.config_entries.subentries.async_init((entry.entry_id, "compte"), context={"source": SOURCE_USER})
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], compte)
    await hass.async_block_till_done(wait_background_tasks=True)
    return r


async def test_deux_adresses(hass, faux_gmail, maison):
    f = await installer(hass)
    entry = f.config_entry
    boite = faux_gmail.autre_boite(AUTRE["username"], "efghefghefghefgh")
    ancien = boite.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    mauvais = await ajouter_adresse(hass, entry, AUTRE | {"password": "non"})
    assert mauvais["errors"] == {"base": "invalid_auth"}
    assert (await ajouter_adresse(hass, entry))["type"] is FlowResultType.CREATE_ENTRY
    f = entry.runtime_data
    # La première lecture de la nouvelle adresse n'agit pas, même hors observation.
    assert maison.suivis == [] and not ancien["lu"]
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678902")
    neuf = boite.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678903")
    # Le même colis annoncé aux deux adresses n'est ajouté qu'une fois.
    double = boite.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678902")
    await f.async_refresh()
    assert [s["tracking_code"] for s in maison.suivis] == ["6A12345678902", "6A12345678903"]
    assert neuf["etiquettes"] == double["etiquettes"] == {"Colis"}
    assert (await ajouter_adresse(hass, entry))["reason"] == "already_configured"
    r = await hass.config_entries.flow.async_init(c.DOMAIN, context={"source": SOURCE_USER})
    assert r["reason"] == "autre_adresse"


async def test_une_adresse_en_panne_n_arrete_pas_l_autre(hass, faux_gmail, maison):
    f = await installer(hass)
    entry = f.config_entry
    boite = faux_gmail.autre_boite(AUTRE["username"], "efghefghefghefgh")
    await ajouter_adresse(hass, entry)
    f = entry.runtime_data
    boite.mdp = "nouveau"
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    await f.async_refresh()
    await hass.async_block_till_done()
    assert len(maison.suivis) == 1 and f.last_update_success
    comptes = hass.states.get("sensor.vaguemestre_last_check").attributes["comptes"]
    assert comptes["test@example.com"] == "ok" and comptes[AUTRE["username"]] != "ok"
    flux = hass.config_entries.flow.async_progress()
    assert flux[0]["context"]["source"] == "reauth"
    r = await hass.config_entries.flow.async_configure(flux[0]["flow_id"], {"password": "nouveau"})
    assert r["reason"] == "reauth_successful"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["password"] == "abcd abcd abcd abcd"
    assert entry.runtime_data.comptes[AUTRE["username"]] == "nouveau"
    assert set(entry.runtime_data.etats.values()) == {"ok"}


async def test_changer_le_mot_de_passe_puis_retirer_l_adresse(hass, faux_gmail, maison):
    entry = (await installer(hass)).config_entry
    boite = faux_gmail.autre_boite(AUTRE["username"], "efghefghefghefgh")
    await ajouter_adresse(hass, entry)
    ident = next(iter(entry.subentries))
    boite.mdp = "nouveau"
    r = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "compte"), context={"source": SOURCE_RECONFIGURE, "subentry_id": ident}
    )
    r = await hass.config_entries.subentries.async_configure(r["flow_id"], {"password": "nouveau"})
    assert r["reason"] == "reconfigure_successful"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.comptes[AUTRE["username"]] == "nouveau"
    hass.config_entries.async_remove_subentry(entry, ident)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert list(entry.runtime_data.comptes) == ["test@example.com"]
    assert entry.runtime_data.memoire["comptes_lus"] == ["test@example.com"]


async def test_memoire_de_la_0_1_0(hass, hass_storage, faux_gmail, maison):
    entry = MockConfigEntry(
        domain=c.DOMAIN, data={"username": "test@example.com", "password": "abcd abcd abcd abcd"}, options=OPTIONS
    )
    ancienne = {"historique_lu": True, "traites": {}, "importe": True}
    hass_storage[f"{c.DOMAIN}.{entry.entry_id}"] = {"version": 1, "minor_version": 1, "key": "", "data": ancienne}
    faux_gmail.recevoir(COLISSIMO, "Votre colis", "Colis 6A12345678901")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(maison.suivis) == 1


def test_utf7():
    assert utf7("Colis reçus & co") == "Colis re&AOc-us &- co"
    assert module.memoire_vide()["traites"] == {}
