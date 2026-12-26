"""Lire un mail de transporteur : numéros, expéditeur, étape. Aucune dépendance à Home Assistant."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parseaddr
from html import unescape

from .transporteurs import TRANSPORTEURS, Texte, Transporteur

ROUTE, DISPO, LIVRE = "route", "dispo", "livre"
MAX_NUMEROS = 6

_IGNORE_EXP = re.compile(r"enquete|satisfaction|actu-|voc\.|retour|newsletter|marketing")
_IGNORE_TEXTE = re.compile(r"(?i)entre de bonnes mains|que vous avez déposé|votre retour")
_LIVRE = re.compile(r"(?i)(a|ont) (bien )?été (livré|remis|retiré|récupéré)|colis [A-Z0-9]+ livré")
_DISPO = re.compile(
    r"(?i)est (toujours )?disponible|arrivé (dans|en|au|à) .{0,25}(relais|locker|point|bureau|consigne)|vous attend"
)
_NOMS = (
    re.compile(r"(?:expédié|confié) par (.{2,40}?) (?:est|a|sera|vous)\b"),
    re.compile(
        r"[Vv]otre colis (?!est |va |sera |a |vous |arrive|n[°' ]|dans |de |en |au |\d)"
        r"([^,;:!?¦]{2,40}?) (?:n°|est |sera |va |a |vous |[A-Z0-9]{3} [A-Z0-9]{3} |\d{8})"
    ),
    re.compile(r"remettre votre colis ([^,;:!?¦]{2,40}?)\. "),
)
_PAS_UN_NOM = re.compile(r"(?i)^(colissimo|chronopost|dpd( france)?|colis.*|gofo.*|[A-Z]{2}\d+.*|GFFR.*)$")


@dataclass(frozen=True)
class Mail:
    """Le contenu utile d'un mail."""

    expediteur: str
    sujet: str
    texte: str
    html: str = ""


@dataclass(frozen=True)
class Lecture:
    """Ce qu'un mail nous apprend. `raison` dit pourquoi il est laissé de côté."""

    transporteur: str = ""
    numeros: list[str] = field(default_factory=list)
    nom: str = ""
    etat: str = ROUTE
    raison: str = ""

    @property
    def ok(self) -> bool:
        return not self.raison


def _decoder(part: Message) -> str:
    contenu = part.get_payload(decode=True)
    if not isinstance(contenu, bytes):
        return str(part.get_payload())
    try:
        return contenu.decode(part.get_content_charset() or "utf-8")
    except (LookupError, UnicodeDecodeError):
        return contenu.decode("utf-8", "replace")


def ouvrir(brut: bytes) -> Mail:
    """Un mail tel que Gmail le donne (RFC 822) → son contenu utile."""
    message = message_from_bytes(brut)
    texte = html = ""
    for part in message.walk():
        genre = part.get_content_type()
        if genre == "text/plain" and not texte:
            texte = _decoder(part)
        elif genre == "text/html" and not html:
            html = _decoder(part)
    try:
        sujet = str(make_header(decode_header(message["Subject"] or "")))
    except (LookupError, UnicodeDecodeError, ValueError):
        sujet = str(message["Subject"] or "")
    return Mail(parseaddr(str(message["From"] or ""))[1], sujet, texte, html)


def nettoyer(brut: str) -> str:
    """Retire les balises, les entités HTML et les caractères invisibles."""
    t = re.sub(r"(?is)<(style|script|head)\b.*?</\1>|<!--.*?-->", " ", brut)
    t = unescape(re.sub(r"<[^>]+>", " ", t)).replace("’", "'")
    t = re.sub("[\u200b-\u200f\ufeff\u00ad]", "", t)
    return re.sub(r"\s+", " ", t)


def trouver_transporteur(expediteur: str, actifs: Iterable[str] | None = None) -> Transporteur | None:
    exp = expediteur.lower()
    for t in TRANSPORTEURS.values():
        if t.expediteur.search(exp):
            return t if actifs is None or t.cle in actifs else None
    return None


def _nom(debut: str) -> str:
    for motif in _NOMS:
        for trouve in motif.findall(debut):
            nom = trouve.replace("_", " ").strip()
            if not _PAS_UN_NOM.search(nom):
                return nom
    return ""


def lire(mail: Mail, actifs: Iterable[str] | None = None) -> Lecture:
    """Analyse un mail. Le HTML ne sert que si la version texte ne donne aucun numéro."""
    transporteur = trouver_transporteur(mail.expediteur, actifs)
    if transporteur is None:
        return Lecture(raison="expediteur")
    sujet = re.sub(r"\s+", " ", mail.sujet)
    versions = [v for v in (mail.texte, mail.html) if v.strip()] or [""]
    numeros: list[str] = []
    texte = ""
    for brut in versions:
        texte = nettoyer(brut)
        numeros = transporteur.numeros(Texte(f"{sujet} ¦ {texte}", brut))
        if numeros:
            break
    debut = f"{sujet} ¦ {texte[:900]}"
    if _IGNORE_EXP.search(mail.expediteur.lower()) or _IGNORE_TEXTE.search(debut):
        return Lecture(transporteur.cle, raison="ignore")
    numeros = list(dict.fromkeys(numeros))
    if not numeros:
        return Lecture(transporteur.cle, raison="sans_numero")
    etat = LIVRE if _LIVRE.search(debut) else DISPO if _DISPO.search(debut) else ROUTE
    return Lecture(transporteur.cle, numeros[:MAX_NUMEROS], _nom(debut) if len(numeros) == 1 else "", etat)
