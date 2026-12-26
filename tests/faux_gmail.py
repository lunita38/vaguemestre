"""Un petit serveur IMAP qui imite Gmail : recherche X-GM-RAW, identifiants et étiquettes."""

import asyncio
import re
from email.message import EmailMessage


def fabriquer(expediteur: str, sujet: str, texte: str = "", html: str = "") -> bytes:
    m = EmailMessage()
    m["From"], m["Subject"], m["To"] = expediteur, sujet, "test@example.com"
    if texte:
        m.set_content(texte)
    if html:
        (m.add_alternative if texte else m.set_content)(html, subtype="html")
    return m.as_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


class FauxGmail:
    def __init__(self, mdp: str = "abcdabcdabcdabcd") -> None:
        self.mdp = mdp
        self.mails: list[dict] = []
        self.commandes: list[str] = []
        self.tous_visible = True
        self.sans_etiquette = False
        self.port = 0
        self.premier_id = 1800000000000000000
        self.autres: dict[str, FauxGmail] = {}

    def autre_boite(self, adresse: str, mdp: str) -> "FauxGmail":
        """Une seconde adresse, servie par le même serveur."""
        boite = self.autres[adresse] = FauxGmail(mdp)
        boite.premier_id += 10**9 * len(self.autres)
        return boite

    def recevoir(self, *args, **kwargs) -> dict:
        n = len(self.mails) + 1
        mail = {"uid": str(n * 7), "id": str(self.premier_id + n), "brut": fabriquer(*args, **kwargs)}
        mail |= {"etiquettes": {r"\Inbox"}, "lu": False}
        self.mails.append(mail)
        return mail

    async def __aenter__(self):
        self._serveur = await asyncio.start_server(self._client, "127.0.0.1", 0)
        self.port = self._serveur.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_):
        self._serveur.close()

    async def _client(self, r, w):
        w.write(b"* OK faux gmail\r\n")
        boite = self
        while ligne := await r.readline():
            texte = ligne.decode().strip()
            tag, _, reste = texte.partition(" ")
            self.commandes.append(reste)
            if reste.startswith("LOGIN"):
                boite = self.autres.get(reste.split()[1].strip('"'), self)
            for sortie in boite._repondre(tag, reste):
                w.write(sortie if isinstance(sortie, bytes) else sortie.encode() + b"\r\n")
            await w.drain()
            if reste == "LOGOUT":
                break
        w.close()

    def _repondre(self, tag, cmd):
        mot = cmd.split()[0]
        if mot == "CAPABILITY":
            yield "* CAPABILITY IMAP4rev1 X-GM-EXT-1 UIDPLUS"
        elif mot == "LOGIN":
            if cmd.split()[2].strip('"') != self.mdp:
                yield f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials (Failure)"
                return
        elif mot == "LIST":
            yield r'* LIST (\HasNoChildren) "/" "INBOX"'
            if self.tous_visible:
                yield r'* LIST (\All \HasNoChildren) "/" "[Gmail]/Tous les messages"'
        elif mot == "SELECT":
            if '"[Gmail]/Tous les messages"' not in cmd:
                yield f"{tag} NO dossier inconnu"
                return
            yield f"* {len(self.mails)} EXISTS"
        elif cmd.startswith("UID SEARCH X-GM-RAW"):
            domaines = re.search(r"from:\((.*)\)", cmd)[1].split(" OR ")
            uids = [
                m["uid"]
                for m in self.mails
                if any(d in m["brut"].decode("utf-8", "replace").split("\r\n")[0] for d in domaines)
            ]
            yield " ".join(["* SEARCH", *uids])
        elif cmd.startswith("UID FETCH"):
            uids, quoi = cmd.split()[2].split(","), cmd
            for i, m in enumerate(self.mails, 1):
                if m["uid"] not in uids:
                    continue
                if "X-GM-MSGID" in quoi:
                    yield f"* {i} FETCH (X-GM-MSGID {m['id']} UID {m['uid']})"
                else:
                    yield f"* {i} FETCH (UID {m['uid']} BODY[] {{{len(m['brut'])}}}"
                    yield m["brut"] + b")\r\n"
        elif cmd.startswith("UID STORE"):
            _, _, uid, action, valeur = cmd.split(" ", 4)
            mail = next(m for m in self.mails if m["uid"] == uid)
            valeur = valeur.strip("()").strip('"')
            if action.endswith("X-GM-LABELS"):
                if self.sans_etiquette:
                    yield f"{tag} BAD refuse"
                    return
                (mail["etiquettes"].add if action[0] == "+" else mail["etiquettes"].discard)(valeur)
            elif action == "+FLAGS":
                mail["lu"] = True
        yield f"{tag} OK fait"
