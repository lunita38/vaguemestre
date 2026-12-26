"""Accès à Gmail par IMAP : chercher, lire et étiqueter les mails.

Tout se fait dans « Tous les messages » : un mail déjà lu ou archivé est donc vu lui aussi.
Chaque mail est repéré par son identifiant Gmail (X-GM-MSGID), qui ne change jamais.
"""

from __future__ import annotations

import asyncio
import base64
import re
from collections.abc import Callable, Iterable
from typing import Self

from aioimaplib import IMAP4_SSL, AioImapException
from homeassistant.util.ssl import get_default_context

from .const import IMAP_PORT, IMAP_SERVEUR

_ID = re.compile(rb"X-GM-MSGID (\d+)")
_UID = re.compile(rb"\bUID (\d+)")
_DOSSIER = re.compile(r'^\((?P<attrs>[^)]*)\) (?:"[^"]*"|NIL) (?P<nom>.+)$')
_PAQUET = 200


class ErreurGmail(Exception):
    """Gmail ne répond pas, ou pas comme prévu."""


class IdentifiantsRefuses(ErreurGmail):
    """Adresse ou mot de passe d'application refusé."""


class DossierIntrouvable(ErreurGmail):
    """« Tous les messages » n'est pas visible en IMAP (réglage des libellés Gmail)."""


def _client_gmail():
    return IMAP4_SSL(IMAP_SERVEUR, IMAP_PORT, timeout=30, ssl_context=get_default_context())


def guillemets(texte: str) -> str:
    """Une chaîne IMAP entre guillemets."""
    return '"' + texte.replace("\\", "\\\\").replace('"', '\\"') + '"'


def utf7(texte: str) -> str:
    """Codage des noms d'étiquettes en IMAP (UTF-7 modifié)."""

    def coder(m: re.Match[str]) -> str:
        return "&" + base64.b64encode(m[0].encode("utf-16-be")).decode().rstrip("=").replace("/", ",") + "-"

    return re.sub(r"[^\x20-\x7e]+", coder, texte.replace("&", "&-"))


class Gmail:
    """Une connexion, à utiliser avec `async with`."""

    def __init__(self, adresse: str, mot_de_passe: str, client: Callable[[], object] = _client_gmail) -> None:
        self._adresse = adresse
        self._mdp = mot_de_passe.replace(" ", "").replace("\u00a0", "")
        self._fabrique = client
        self._imap = None

    async def __aenter__(self) -> Self:
        try:
            self._imap = self._fabrique()
            await self._imap.wait_hello_from_server()
            rep = await self._imap.login(self._adresse, self._mdp)
            if rep.result != "OK":
                detail = b" ".join(bytes(x) for x in rep.lines).decode("utf-8", "replace")
                if re.search(r"(?i)unavailable|temporar|limit|too many", detail):
                    raise ErreurGmail("Gmail limite les connexions pour le moment")
                raise IdentifiantsRefuses
            await self._ouvrir_tous_les_messages()
        except (AioImapException, TimeoutError, OSError) as err:
            await self.__aexit__()
            raise ErreurGmail(str(err) or type(err).__name__) from err
        except ErreurGmail:
            await self.__aexit__()
            raise
        return self

    async def __aexit__(self, *_exc) -> None:
        if self._imap is None:
            return
        try:
            async with asyncio.timeout(5):
                await self._imap.logout()
        except (AioImapException, TimeoutError, OSError):
            pass
        self._imap = None

    async def _ouvrir_tous_les_messages(self) -> None:
        rep = await self._imap.list('""', '"*"')
        for ligne in rep.lines:
            m = _DOSSIER.match(bytes(ligne).decode("ascii", "replace"))
            if m and "\\All" in m["attrs"].split():
                nom = m["nom"] if m["nom"].startswith('"') else guillemets(m["nom"])
                if (await self._imap.select(nom)).result == "OK":
                    return
        raise DossierIntrouvable

    async def _uid(self, commande: str, *args: str):
        try:
            rep = await self._imap.uid(commande, *args)
        except (AioImapException, TimeoutError, OSError) as err:
            raise ErreurGmail(str(err) or type(err).__name__) from err
        if rep.result != "OK":
            raise ErreurGmail(f"{commande} : réponse {rep.result}")
        return rep

    async def chercher(self, domaines: Iterable[str], jours: int) -> dict[str, str]:
        """Les mails récents de ces expéditeurs : {identifiant Gmail: UID}, du plus ancien au plus récent."""
        requete = f"newer_than:{jours}d from:({' OR '.join(sorted(set(domaines)))})"
        try:
            rep = await self._imap.uid_search("X-GM-RAW", guillemets(requete), charset=None)
        except (AioImapException, TimeoutError, OSError) as err:
            raise ErreurGmail(str(err) or type(err).__name__) from err
        if rep.result != "OK":
            raise ErreurGmail(f"recherche : réponse {rep.result}")
        # La dernière ligne est le message de fin (« SEARCH completed ») : seuls les nombres comptent.
        uids = [u.decode() for u in bytes(rep.lines[0]).split() if u.isdigit()] if rep.lines else []
        mails: dict[str, str] = {}
        for i in range(0, len(uids), _PAQUET):
            rep = await self._uid("FETCH", ",".join(uids[i : i + _PAQUET]), "(UID X-GM-MSGID)")
            for ligne in rep.lines:
                ident, uid = _ID.search(bytes(ligne)), _UID.search(bytes(ligne))
                if ident and uid:
                    mails[ident[1].decode()] = uid[1].decode()
        return dict(sorted(mails.items(), key=lambda m: int(m[0])))

    async def lire(self, uid: str) -> bytes:
        """Le mail entier, sans le marquer comme lu."""
        rep = await self._uid("FETCH", uid, "(BODY.PEEK[])")
        for ligne in rep.lines:
            if isinstance(ligne, bytearray):
                return bytes(ligne)
        raise ErreurGmail("mail vide")

    async def ranger(self, uid: str, etiquette: str, archiver: bool) -> None:
        """Marque le mail comme lu, l'étiquette et, si demandé, le sort de la boîte de réception."""
        await self._uid("STORE", uid, "+X-GM-LABELS", f"({guillemets(utf7(etiquette))})")
        await self._uid("STORE", uid, "+FLAGS", r"(\Seen)")
        if archiver:
            await self._uid("STORE", uid, "-X-GM-LABELS", r"(\Inbox)")
