"""Capteurs : dernière lecture, mails non reconnus, journal, et mémoire des regroupements."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import VaguemestreConfigEntry
from .const import DOMAIN, VERSION
from .coordinator import Vaguemestre


@dataclass(frozen=True, kw_only=True)
class Description(SensorEntityDescription):
    valeur: Callable[[Vaguemestre], Any]
    attributs: Callable[[Vaguemestre], dict[str, Any]] = lambda f: {}
    toujours: bool = False


CAPTEURS = (
    Description(
        key="regroupements",
        translation_key="regroupements",
        icon="mdi:package-variant-closed",
        valeur=lambda f: len(f.memoire["fusions"]) + len(f.memoire["commandes"]),
        attributs=lambda f: {
            "vaguemestre": "carte",
            "fusions": [list(g["numeros"]) for g in f.memoire["fusions"]],
            "commandes": [{"nom": g["nom"], "numeros": list(g["numeros"])} for g in f.memoire["commandes"]],
            "liste": f.liste,
            "compteur": f.compteur,
            "observation": f.observation,
        },
        toujours=True,
    ),
    Description(
        key="derniere_lecture",
        translation_key="derniere_lecture",
        icon="mdi:email-check-outline",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        valeur=lambda f: f.data,
        attributs=lambda f: {"comptes": dict(f.etats)},
    ),
    Description(
        key="mails_non_reconnus",
        translation_key="mails_non_reconnus",
        icon="mdi:email-alert-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        valeur=lambda f: len(f.memoire["non_reconnus"]),
        attributs=lambda f: {"mails": list(f.memoire["non_reconnus"])},
        toujours=True,
    ),
    Description(
        key="journal",
        translation_key="journal",
        icon="mdi:notebook-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        valeur=lambda f: len(f.memoire["journal"]),
        attributs=lambda f: {"mails": list(f.memoire["journal"])},
        toujours=True,
    ),
)


def appareil(facteur: Vaguemestre) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, facteur.config_entry.entry_id)},
        name="Vaguemestre",
        manufacturer="Vaguemestre",
        sw_version=VERSION,
        entry_type=DeviceEntryType.SERVICE,
        configuration_url="https://github.com/lunita38/vaguemestre",
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: VaguemestreConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(Capteur(entry.runtime_data, d) for d in CAPTEURS)


class Capteur(CoordinatorEntity[Vaguemestre], SensorEntity):
    _attr_has_entity_name = True
    # Longues listes et numéros de colis : jamais dans l'historique.
    _unrecorded_attributes = frozenset({"fusions", "commandes", "mails", "liste", "compteur", "comptes"})
    entity_description: Description

    def __init__(self, facteur: Vaguemestre, description: Description) -> None:
        super().__init__(facteur)
        self.entity_description = description
        self._attr_unique_id = f"{facteur.config_entry.entry_id}_{description.key}"
        self._attr_device_info = appareil(facteur)

    @property
    def available(self) -> bool:
        return self.entity_description.toujours or super().available

    @property
    def native_value(self) -> Any:
        return self.entity_description.valeur(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.entity_description.attributs(self.coordinator)
