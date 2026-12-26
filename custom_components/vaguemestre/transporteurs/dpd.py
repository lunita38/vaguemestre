"""DPD (dont les relais Pickup : l'adresse commence par « dpd@ »)."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(r"\b\d{14}\b")


class Dpd(Transporteur):
    cle = "dpd"
    nom = "DPD"
    recherche = ("dpd.fr", "pickup.fr")
    expediteur = re.compile(r"^dpd@|dpd\.fr")

    def numeros(self, mail: Texte) -> list[str]:
        return _NUMERO.findall(mail.tout)
