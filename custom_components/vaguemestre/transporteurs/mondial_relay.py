"""Mondial Relay : 8, 10 ou 12 chiffres, juste après le mot « colis »."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(r"(?i)colis\s[^¦.!]{0,45}?\b(\d{8}|\d{10}|\d{12})\b")


class MondialRelay(Transporteur):
    cle = "mondial_relay"
    nom = "Mondial Relay"
    recherche = ("mondialrelay.fr",)
    expediteur = re.compile(r"mondialrelay\.fr")

    def numeros(self, mail: Texte) -> list[str]:
        return _NUMERO.findall(mail.tout)
