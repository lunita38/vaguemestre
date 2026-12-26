"""La Poste : Colissimo et Chronopost."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(r"\b(?:[A-Z]{2}\d{9}[A-Z]{2}|\d[A-Z]\d{11})\b")
_LIEN = re.compile(r"(?:numLt=|NumerosLT=|code=)([A-Z0-9]{13})\b")


class LaPoste(Transporteur):
    cle = "laposte"
    nom = "La Poste"
    recherche = ("laposte.info", "chronopost.fr", "pickup.fr")
    expediteur = re.compile(r"laposte\.info|chronopost|^colissimo@")

    def numeros(self, mail: Texte) -> list[str]:
        return _NUMERO.findall(mail.tout) or _LIEN.findall(mail.brut)
