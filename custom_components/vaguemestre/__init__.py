"""Vaguemestre : lit les mails des transporteurs et tient le suivi des colis à jour."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CARTE_URL, DOMAIN, VERSION
from .coordinator import Vaguemestre
from .services import enregistrer_actions

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type VaguemestreConfigEntry = ConfigEntry[Vaguemestre]


@websocket_api.websocket_command({"type": "vaguemestre/version"})
@callback
def _ws_version(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Permet à la carte de savoir si elle est plus ancienne que l'intégration."""
    connection.send_result(msg["id"], {"version": VERSION})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Sert la carte (aucune ressource à ajouter à la main) et déclare les actions."""
    js = Path(__file__).parent / "www" / "vaguemestre-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARTE_URL, str(js), False)])
    add_extra_js_url(hass, f"{CARTE_URL}?v={VERSION}")
    websocket_api.async_register_command(hass, _ws_version)
    enregistrer_actions(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: VaguemestreConfigEntry) -> bool:
    facteur = Vaguemestre(hass, entry)
    await facteur.async_demarrer()
    entry.runtime_data = facteur
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_recharger))
    # En tâche de fond : la première lecture parcourt deux semaines de mails.
    entry.async_create_background_task(hass, facteur.async_refresh(), f"{DOMAIN}_premiere_lecture")
    return True


async def _recharger(hass: HomeAssistant, entry: VaguemestreConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: VaguemestreConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: VaguemestreConfigEntry) -> None:
    await Vaguemestre(hass, entry).async_oublier()
