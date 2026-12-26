"""Constantes de Vaguemestre."""

from __future__ import annotations

import json
from pathlib import Path

DOMAIN = "vaguemestre"
VERSION: str = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))["version"]

IMAP_SERVEUR = "imap.gmail.com"
IMAP_PORT = 993

SOUS_ENTREE_COMPTE = "compte"

CONF_IGNORES = "transporteurs_ignores"
CONF_INTERVALLE = "intervalle"
CONF_OBSERVATION = "observation"
CONF_APRES_LECTURE = "apres_lecture"
CONF_ETIQUETTE = "etiquette"
CONF_LISTE = "liste"
CONF_COMPTEUR = "compteur"
CONF_NOTIFICATION = "notification"

APRES_ARCHIVER = "etiqueter_archiver"
APRES_ETIQUETER = "etiqueter"
APRES_RIEN = "rien"

DEFAUT_INTERVALLE = 2
DEFAUT_ETIQUETTE = "Colis"

JOURS_DE_MAILS = 14
JOURS_PICKUP = 21
JOURS_GROUPES = 90
ESSAIS_MAX = 3
ATTENTE_SUIVI = 90

AGREGATEUR = "sensor.parcel_aggregator_"
ENTRANTS = AGREGATEUR + "incoming_parcels"
LIVRES = AGREGATEUR + "delivered_parcels"
SORTANTS = AGREGATEUR + "outgoing_parcels"
SORTANTS_LIVRES = AGREGATEUR + "outgoing_delivered_parcels"
A_RETIRER = AGREGATEUR + "awaiting_pickup"
VERS_RELAIS = AGREGATEUR + "en_route_to_pickup_point"

EVENT_COLIS_AJOUTE = "vaguemestre_colis_ajoute"
CARTE_URL = "/vaguemestre/vaguemestre-card.js"
