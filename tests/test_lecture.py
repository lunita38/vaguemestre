"""Un mail d'essai par transporteur et par étape. Textes imités, numéros inventés."""

import pytest

from custom_components.vaguemestre.lecture import DISPO, LIVRE, ROUTE, Mail, lire, nettoyer, ouvrir
from custom_components.vaguemestre.transporteurs import TRANSPORTEURS

from .faux_gmail import fabriquer

CAS = [
    # expéditeur, sujet, texte, transporteur, numéros, nom, étape
    ("noreply@notif-colissimo-laposte.info", "Votre colis BOUTIQUE_X est en route", "Le colis n° 6A12345678901 arrive.", "laposte", ["6A12345678901"], "BOUTIQUE X", ROUTE),
    ("noreply@notif-colissimo-laposte.info", "Votre colis est disponible", "Colis 6A12345678901 à retirer.", "laposte", ["6A12345678901"], "", DISPO),
    ("noreply@notif-colissimo-laposte.info", "Votre colis a été livré", "Colis 6A12345678901.", "laposte", ["6A12345678901"], "", LIVRE),
    ("chronopost@network1.pickup.fr", "Votre colis Chronopost", "Le colis XY123456789FR expédié par Atelier Bleu est en transit.", "laposte", ["XY123456789FR"], "Atelier Bleu", ROUTE),
    ("noreply@chronopost.fr", "Votre colis Chronopost", "Le colis XY123456789FR expédié par Atelier Bleu est en transit.", "laposte", ["XY123456789FR"], "Atelier Bleu", ROUTE),
    ("dpd@network1.pickup.fr", "Votre colis est arrivé", "Votre colis 01234567890123 vous attend au relais.", "dpd", ["01234567890123"], "", DISPO),
    ("noreply@info.colisprive.com", "Votre colis arrive", "Suivi Q12 345 6AB 789 .", "colis_prive", ["Q123456AB789"], "", ROUTE),
    ("noreply@info.colisprive.com", "Votre colis arrive", "https://x.fr/?numColis=Q1234567890175000", "colis_prive", ["Q12345678901"], "", ROUTE),
    ("contact@mondialrelay.fr", "Votre colis est disponible", "Votre colis n° 12345678 est disponible au Locker.", "mondial_relay", ["12345678"], "", DISPO),
    ("info@gls-group.com", "Votre envoi", "Numéro de suivi : 00ABCD12345678", "gls", ["00ABCD12345678"], "", ROUTE),
    ("info@gls-group.com", "Votre envoi", "Votre colis 00L1B3BX arrive demain.", "gls", ["00L1B3BX"], "", ROUTE),
    ("noreply@dhl.com", "Votre colis DHL", "Votre colis JD014600001234567890 arrive.", "dhl", ["JD014600001234567890"], "", ROUTE),
    ("noreply@dhl.com", "Votre envoi", "Le colis 1234567890 arrive. Service client +33 1 23 45 67 89", "dhl", ["1234567890"], "", ROUTE),
    ("mcinfo@ups.com", "Votre colis UPS", "Suivi 1Z12345E0205271688", "ups", ["1Z12345E0205271688"], "", ROUTE),
    ("trackingupdates@fedex.com", "Votre envoi", "Numéro de suivi : 123456789012", "fedex", ["123456789012"], "", ROUTE),
    ("noreply@colisweb.com", "Votre livraison", "Numéro de suivi 12345678901", "colisweb", ["12345678901"], "", ROUTE),
    ("noreply@paack.co", "Votre colis", "Suivi : ABC1234", "paack", ["ABC1234"], "", ROUTE),
    ("info@novapost.com", "Votre colis", "Votre colis 20450000000001 arrive", "nova_post", ["20450000000001"], "", ROUTE),
    ("a@yunexpress.com", "Parcel", "YT1234567890123456", "yunexpress", ["YT1234567890123456"], "", ROUTE),
    ("a@cainiao.com", "Parcel", "LP00123456789012", "cainiao", ["LP00123456789012"], "", ROUTE),
    ("a@4px.com", "Parcel", "4PX3000123456789CN", "fourpx", ["4PX3000123456789CN"], "", ROUTE),
    ("a@sypost.net", "Parcel", "SYAE001234567", "sunyou", ["SYAE001234567"], "", ROUTE),
    ("a@equick.cn", "Parcel", "EQKFR0000000001YQ", "equick", ["EQKFR0000000001YQ"], "", ROUTE),
    ("no-reply@gofo.com", "Votre colis GFFR12345678901234 livré", "Bonjour", "gofo", ["GFFR12345678901234"], "", LIVRE),
]


@pytest.mark.parametrize(("exp", "sujet", "texte", "cle", "numeros", "nom", "etat"), CAS)
def test_mails(exp, sujet, texte, cle, numeros, nom, etat):
    lu = lire(Mail(exp, sujet, texte))
    assert (lu.transporteur, lu.numeros, lu.nom, lu.etat, lu.ok) == (cle, numeros, nom, etat, True)


def test_enquete_ignoree():
    assert lire(Mail("enquete@laposte.info", "Votre avis", "Colis 6A12345678901")).raison == "ignore"


def test_depot_ignore():
    texte = "Le colis 6A12345678901 que vous avez déposé est parti."
    assert lire(Mail("noreply@laposte.info", "Suivi", texte)).raison == "ignore"


def test_sans_numero():
    assert lire(Mail("noreply@laposte.info", "Bonjour", "Rien ici")).raison == "sans_numero"


def test_transporteur_decoche():
    assert lire(Mail("noreply@laposte.info", "Colis", "6A12345678901"), ["dpd"]).raison == "expediteur"


def test_plusieurs_numeros_sans_nom():
    lu = lire(Mail("noreply@laposte.info", "Votre colis ACME est en route", "6A12345678901 et 6A12345678902"))
    assert lu.numeros == ["6A12345678901", "6A12345678902"]
    assert lu.nom == ""


def test_html_quand_le_texte_ne_suffit_pas():
    mail = ouvrir(fabriquer("noreply@laposte.info", "Votre colis", "Voir la version web", "<p>Colis <b>6A12345678901</b></p>"))
    assert lire(mail).numeros == ["6A12345678901"]


def test_sujet_code():
    assert ouvrir(fabriquer("a@dpd.fr", "Votre colis est arrivé", "x")).sujet == "Votre colis est arrivé"


def test_nettoyer():
    assert nettoyer("<style>a{}</style><p>n&deg;&nbsp;1\u200b2 l’été</p>").strip() == "n° 12 l'été"


def test_chaque_transporteur_a_son_essai():
    assert {cas[3] for cas in CAS} == set(TRANSPORTEURS)


def test_faux_expediteur():
    assert lire(Mail("promo@grandups.com", "Colis", "1Z12345E0205271688")).raison == "expediteur"
