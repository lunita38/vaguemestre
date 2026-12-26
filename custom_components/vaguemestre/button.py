"""Bouton « Relever le courrier » : lire les mails sans attendre."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VaguemestreConfigEntry
from .coordinator import Vaguemestre
from .sensor import appareil


async def async_setup_entry(
    hass: HomeAssistant, entry: VaguemestreConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ReleverLeCourrier(entry.runtime_data)])


class ReleverLeCourrier(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "relever"
    _attr_icon = "mdi:mailbox-open-outline"

    def __init__(self, facteur: Vaguemestre) -> None:
        self._facteur = facteur
        self._attr_unique_id = f"{facteur.config_entry.entry_id}_relever"
        self._attr_device_info = appareil(facteur)

    async def async_press(self) -> None:
        await self._facteur.async_refresh()
