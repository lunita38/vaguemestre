"""Base commune : ce qu'un transporteur doit savoir faire."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Texte:
    """Un mail prêt à lire : `tout` = sujet et texte nettoyés, `brut` = contenu d'origine (liens compris)."""

    tout: str
    brut: str


class Transporteur:
    """Un transporteur : ses expéditeurs, et la façon de trouver ses numéros."""

    cle: str = ""
    """Domaine de l'intégration qui fait le suivi (`<cle>.track_parcel`)."""

    nom: str = ""
    """Nom affiché dans la liste « Colis sans suivi » et les notifications."""

    recherche: tuple[str, ...] = ()
    """Domaines cherchés dans Gmail."""

    expediteur: re.Pattern[str]
    """Reconnaît l'adresse de l'expéditeur (en minuscules)."""

    def numeros(self, mail: Texte) -> list[str]:
        raise NotImplementedError
