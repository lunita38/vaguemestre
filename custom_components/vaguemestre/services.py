"""Actions de Vaguemestre, utilisées par la carte et disponibles dans les automatisations."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .coordinator import Vaguemestre
from .transporteurs import TRANSPORTEURS

_NUMERO = vol.All(cv.string, vol.Length(min=1))
_NUMEROS = vol.All(cv.ensure_list, [_NUMERO])


@callback
def _facteur(hass: HomeAssistant) -> Vaguemestre:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise ServiceValidationError("Vaguemestre n'est pas démarré")


@callback
def enregistrer_actions(hass: HomeAssistant) -> None:
    async def fusionner(call: ServiceCall) -> None:
        facteur = _facteur(hass)
        facteur.groupes.fusionner(call.data["numeros"])
        await facteur.async_enregistrer()

    async def separer(call: ServiceCall) -> None:
        facteur = _facteur(hass)
        if not facteur.groupes.separer(call.data["numero"]):
            raise ServiceValidationError("Ce colis n'est fusionné avec aucun autre")
        await facteur.async_enregistrer()

    async def regrouper(call: ServiceCall) -> None:
        facteur = _facteur(hass)
        facteur.groupes.regrouper(call.data["nom"], call.data["numeros"])
        await facteur.async_enregistrer()

    async def detacher(call: ServiceCall) -> None:
        facteur = _facteur(hass)
        if not facteur.groupes.detacher(call.data["numero"]):
            raise ServiceValidationError("Ce colis ne fait partie d'aucune commande")
        await facteur.async_enregistrer()

    async def fusionner_ligne(call: ServiceCall) -> None:
        await _facteur(hass).async_fusionner_ligne(call.data["ligne"], call.data["numero"])

    async def suivre(call: ServiceCall) -> None:
        await _facteur(hass).async_suivre(
            call.data["transporteur"], [call.data["numero"].replace(" ", "")], call.data["contenu"].strip()
        )

    async def relire(call: ServiceCall) -> None:
        await _facteur(hass).async_relire(call.data["jours"])

    async def importer(call: ServiceCall) -> None:
        await _facteur(hass).async_importer()

    for nom, fonction, schema in (
        ("fusionner", fusionner, {vol.Required("numeros"): vol.All(_NUMEROS, vol.Length(min=2))}),
        ("separer", separer, {vol.Required("numero"): _NUMERO}),
        ("regrouper", regrouper, {vol.Optional("nom", default=""): cv.string, vol.Required("numeros"): _NUMEROS}),
        ("detacher", detacher, {vol.Required("numero"): _NUMERO}),
        ("fusionner_ligne", fusionner_ligne, {vol.Required("ligne"): cv.string, vol.Required("numero"): _NUMERO}),
        (
            "suivre",
            suivre,
            {
                vol.Required("transporteur"): vol.In(list(TRANSPORTEURS)),
                vol.Required("numero"): _NUMERO,
                vol.Optional("contenu", default=""): cv.string,
            },
        ),
        ("relire", relire, {vol.Optional("jours", default=2): vol.All(vol.Coerce(int), vol.Range(1, 14))}),
        ("importer", importer, {}),
    ):
        hass.services.async_register(DOMAIN, nom, fonction, schema=vol.Schema(schema))
