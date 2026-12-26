"""GLS. Motif supposé : aucun vrai mail n'a encore permis de le vérifier."""

import re

from .base import Texte, Transporteur

_NUMERO = re.compile(
    r"(?i)(?:colis|suivi|envoi|parcel|tracking)[^¦.!]{0,30}?\b([A-Z0-9]*\d{8,}[A-Z0-9]*|(?=[A-Z]*\d)[A-Z0-9]{8})\b"
)


class Gls(Transporteur):
    cle = "gls"
    nom = "GLS"
    recherche = ("gls-group.com", "gls-france.com")
    expediteur = re.compile(r"gls-")

    def numeros(self, mail: Texte) -> list[str]:
        return _NUMERO.findall(mail.tout)
