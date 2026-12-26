"""Les autres transporteurs de la famille Parcel Aggregator qui livrent en France.

Leurs motifs viennent des formats acceptés par leurs intégrations
(https://ha-parcel-integrations.github.io/carriers/), pas de vrais mails : à confirmer à l'usage.
Quand l'un d'eux demande plus qu'un motif, il mérite son propre fichier.
"""

import re

from .base import Texte, Transporteur

# Un numéro sans forme reconnaissable n'est accepté que juste après un de ces mots.
_AVANT = r"(?i:colis|suivi|envoi|livraison|parcel|tracking|shipment)[^¦.!]{0,30}?\b"
_POSTAL = r"\b[A-Z]{2}\d{9}[A-Z]{2}\b"


class Simple(Transporteur):
    """Un transporteur décrit par ses domaines et un motif."""

    def __init__(self, cle: str, nom: str, domaines: tuple[str, ...], motif: str) -> None:
        self.cle, self.nom, self.recherche = cle, nom, domaines
        self.expediteur = re.compile("|".join(rf"[@.]{re.escape(d)}$" for d in domaines))
        self._motif = re.compile(motif)

    def numeros(self, mail: Texte) -> list[str]:
        return self._motif.findall(mail.tout)


AUTRES = (
    Simple(
        "dhl",
        "DHL",
        ("dhl.com", "dhl.fr", "dhl.de"),
        rf"\bJJ?D\d{{18,24}}\b|\b3S[A-Z]{{3}}\d{{10}}\b|{_POSTAL}|(?<![\d+])(?:00340\d{{15}}|\d{{10}})(?!\d)",
    ),
    Simple("ups", "UPS", ("ups.com",), r"\b1Z[A-Z0-9]{16}\b"),
    Simple("fedex", "FedEx", ("fedex.com",), _AVANT + r"(\d{20}|\d{15}|\d{12})\b"),
    Simple("colisweb", "Colisweb", ("colisweb.com",), _AVANT + r"(\d{8,32})\b"),
    Simple("paack", "Paack", ("paack.co", "paack.com"), _AVANT + r"((?=[A-Z]*\d)[A-Z0-9]{6,10})\b"),
    Simple("nova_post", "Nova Post", ("novapost.com", "novaposhta.ua"), _AVANT + r"(\d{14})\b"),
    Simple("yunexpress", "YunExpress", ("yunexpress.com", "yuntrack.com"), r"\bYT\d{16}\b"),
    Simple("cainiao", "Cainiao", ("cainiao.com",), rf"\bLP\d{{14,18}}\b|{_POSTAL}"),
    Simple("fourpx", "4PX", ("4px.com",), rf"\b4PX[A-Z0-9]{{10,20}}\b|{_POSTAL}"),
    Simple("sunyou", "SunYou", ("sypost.net", "sypost.com"), rf"\bSY[A-Z0-9]{{9,20}}\b|{_POSTAL}"),
    Simple("equick", "Equick", ("equick.cn",), r"\bEQK[A-Z]{2}\d{10}YQ\b"),
)
