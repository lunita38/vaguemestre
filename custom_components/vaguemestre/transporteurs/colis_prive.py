"""Colis Privé : numéro écrit par groupes de trois, ou dans le lien de suivi."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(r"\b(?:[A-Z0-9]{3} ){3}[A-Z0-9]{3}\b(?=[ .,!])")
_LIEN = re.compile(r"(?i)numColis=([A-Z0-9]{11,12})\d{5}\b")


class ColisPrive(Transporteur):
    cle = "colis_prive"
    nom = "Colis Privé"
    recherche = ("colisprive.com",)
    expediteur = re.compile(r"colisprive\.com")

    def numeros(self, mail: Texte) -> list[str]:
        ecrits = [n.replace(" ", "") for n in _NUMERO.findall(mail.tout) if re.search(r"\d{3}", n)]
        return ecrits or _LIEN.findall(mail.brut)
