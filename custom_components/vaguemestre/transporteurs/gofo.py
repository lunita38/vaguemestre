"""GOFO Express."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(r"\b[A-Z]{4}\d{14}\b")


class Gofo(Transporteur):
    cle = "gofo"
    nom = "GOFO"
    recherche = ("gofo.com",)
    expediteur = re.compile(r"gofo\.com")

    def numeros(self, mail: Texte) -> list[str]:
        return _NUMERO.findall(mail.tout)
