"""Colis réunis : doublons (un colis, plusieurs numéros) et commandes (plusieurs colis)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from .transporteurs import TRANSPORTEURS

_MARQUES = "|".join(re.escape(nom) for nom in ("Colissimo", "Chronopost", *(t.nom for t in TRANSPORTEURS.values())))
_FIN_DE_LIGNE = re.compile(rf"(?i) ({_MARQUES}) [A-Z0-9]{{6,}}$")


def nom_de_ligne(ligne: str) -> str:
    """« 🏠 Casque GOFO GFFR… » → « Casque »."""
    return re.sub(r"^[🏠📍] ", "", _FIN_DE_LIGNE.sub("", ligne)).strip()


class Groupes:
    """Travaille directement sur les listes gardées en mémoire (`fusions` et `commandes`)."""

    def __init__(self, fusions: list[dict], commandes: list[dict], aujourdhui: str) -> None:
        self.fusions = fusions
        self.commandes = commandes
        self._jour = aujourdhui

    @staticmethod
    def _trouver(groupes: list[dict], numero: str) -> dict | None:
        return next((g for g in groupes if numero in g["numeros"]), None)

    def fusionner(self, numeros: Iterable[str]) -> None:
        """Ces numéros désignent le même colis."""
        tous: list[str] = []
        for n in numeros:
            groupe = self._trouver(self.fusions, n)
            if groupe:
                self.fusions.remove(groupe)
            tous += groupe["numeros"] if groupe else [n]
        tous = list(dict.fromkeys(tous))
        if len(tous) > 1:
            self.fusions.append({"numeros": tous, "vu": self._jour})

    def separer(self, numero: str) -> bool:
        groupe = self._trouver(self.fusions, numero)
        if groupe:
            self.fusions.remove(groupe)
        return groupe is not None

    def nommer(self, nom: str, numero: str) -> None:
        """Donne un nom à un colis suivi. S'il en a déjà un, le nouveau s'y ajoute."""
        groupe = self._trouver(self.commandes, numero)
        if groupe is None:
            self.commandes.append({"nom": nom, "numeros": [numero], "vu": self._jour})
        elif nom.lower() not in groupe["nom"].lower():
            groupe["nom"] = f"{groupe['nom']} + {nom}" if groupe["nom"] else nom

    def regrouper(self, nom: str, numeros: Iterable[str]) -> None:
        """Ces colis font partie de la même commande. Un nom déjà donné est gardé."""
        numeros = list(numeros)
        groupes = [g for n in numeros if (g := self._trouver(self.commandes, n))]
        cible = groupes[0] if groupes else {"nom": nom, "numeros": [], "vu": self._jour}
        if not groupes:
            self.commandes.append(cible)
        for g in groupes[1:]:
            if g is not cible and g in self.commandes:
                self.commandes.remove(g)
                cible["numeros"] += g["numeros"]
        cible["numeros"] = list(dict.fromkeys(cible["numeros"] + numeros))
        cible["vu"] = self._jour

    def detacher(self, numero: str) -> bool:
        groupe = self._trouver(self.commandes, numero)
        if groupe is None:
            return False
        groupe["numeros"].remove(numero)
        if not groupe["numeros"]:
            self.commandes.remove(groupe)
        return True

    def entretenir(self, connus: set[str], limite: str) -> bool:
        """Oublie les groupes dont aucun colis n'a été vu depuis la date limite."""
        change = False
        for liste in (self.fusions, self.commandes):
            for g in list(liste):
                if connus.intersection(g["numeros"]):
                    change |= g["vu"] != self._jour
                    g["vu"] = self._jour
                elif g["vu"] < limite:
                    liste.remove(g)
                    change = True
        return change

    def importer(self, fusions: str, commandes: str) -> None:
        """Reprend les anciennes entrées : « A+B;C+D » et « Nom=N1,N2;Nom2=N3 »."""
        for bloc in fusions.split(";"):
            numeros = [n for n in bloc.split("+") if n]
            if len(numeros) > 1:
                self.fusionner(numeros)
        for bloc in commandes.split(";"):
            nom, egal, liste = bloc.rpartition("=")
            numeros = [n for n in liste.split(",") if n]
            if egal and numeros:
                self.regrouper(nom, numeros)
