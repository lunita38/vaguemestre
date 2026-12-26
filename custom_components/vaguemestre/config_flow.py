"""Formulaires : compte Gmail, puis réglages."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.script import async_validate_actions_config
from homeassistant.helpers.selector import (
    ActionSelector,
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import const as c
from .gmail import DossierIntrouvable, ErreurGmail, Gmail, IdentifiantsRefuses
from .transporteurs import TRANSPORTEURS

COMPTE = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
        vol.Required(CONF_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
    }
)

REGLAGES = vol.Schema(
    {
        vol.Required(c.CONF_OBSERVATION, default=True): BooleanSelector(),
        vol.Optional(c.CONF_IGNORES, default=[]): SelectSelector(
            SelectSelectorConfig(
                options=[SelectOptionDict(value=t.cle, label=t.nom) for t in TRANSPORTEURS.values()],
                multiple=True,
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Required(c.CONF_INTERVALLE, default=c.DEFAUT_INTERVALLE): NumberSelector(
            NumberSelectorConfig(min=1, max=60, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX)
        ),
        vol.Required(c.CONF_APRES_LECTURE, default=c.APRES_ARCHIVER): SelectSelector(
            SelectSelectorConfig(
                options=[c.APRES_ARCHIVER, c.APRES_ETIQUETER, c.APRES_RIEN],
                translation_key=c.CONF_APRES_LECTURE,
                mode=SelectSelectorMode.LIST,
            )
        ),
        vol.Required(c.CONF_ETIQUETTE, default=c.DEFAUT_ETIQUETTE): TextSelector(),
        vol.Required(c.CONF_LISTE): EntitySelector(EntitySelectorConfig(domain="todo")),
        vol.Optional(c.CONF_COMPTEUR): EntitySelector(EntitySelectorConfig(domain="counter")),
        vol.Optional(c.CONF_NOTIFICATION): ActionSelector(),
    }
)


async def _verifier_compte(donnees: Mapping[str, Any]) -> dict[str, str]:
    try:
        async with Gmail(donnees[CONF_USERNAME].strip(), donnees[CONF_PASSWORD]):
            return {}
    except IdentifiantsRefuses:
        return {"base": "invalid_auth"}
    except DossierIntrouvable:
        return {"base": "dossier"}
    except (ErreurGmail, ValueError):
        return {"base": "cannot_connect"}


async def _verifier_reglages(hass: HomeAssistant, donnees: Mapping[str, Any]) -> dict[str, str]:
    if len(donnees.get(c.CONF_IGNORES, [])) == len(TRANSPORTEURS):
        return {c.CONF_IGNORES: "aucun_transporteur"}
    if not donnees[c.CONF_ETIQUETTE].strip():
        return {c.CONF_ETIQUETTE: "etiquette_vide"}
    if actions := donnees.get(c.CONF_NOTIFICATION):
        try:
            await async_validate_actions_config(hass, cv.SCRIPT_SCHEMA(actions))
        except (vol.Invalid, HomeAssistantError):
            return {c.CONF_NOTIFICATION: "notification_invalide"}
    return {}


class VaguemestreConfigFlow(ConfigFlow, domain=c.DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._compte: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_USERNAME] = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
            self._abort_if_unique_id_configured()
            errors = await _verifier_compte(user_input)
            if not errors:
                self._compte = user_input
                return await self.async_step_reglages()
        schema = self.add_suggested_values_to_schema(COMPTE, {CONF_USERNAME: (user_input or {}).get(CONF_USERNAME)})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reglages(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _verifier_reglages(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title="Vaguemestre", data=self._compte, options=user_input)
        proposes = user_input or {
            cle: entite
            for cle, entite in ((c.CONF_LISTE, "todo.colis"), (c.CONF_COMPTEUR, "counter.colis_en_pickup"))
            if self.hass.states.get(entite)
        }
        return self.async_show_form(
            step_id="reglages",
            data_schema=self.add_suggested_values_to_schema(REGLAGES, proposes),
            errors=errors,
        )

    async def _changer_compte(self, step: str, entry: ConfigEntry, user_input: dict[str, Any] | None):
        errors: dict[str, str] = {}
        if user_input is not None:
            compte = {CONF_USERNAME: entry.data[CONF_USERNAME], CONF_PASSWORD: user_input[CONF_PASSWORD]}
            errors = await _verifier_compte(compte)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=compte)
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): COMPTE.schema[CONF_PASSWORD]}),
            description_placeholders={"compte": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._changer_compte("reauth_confirm", self._get_reauth_entry(), user_input)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._changer_compte("reconfigure", self._get_reconfigure_entry(), user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return VaguemestreOptionsFlow()


class VaguemestreOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _verifier_reglages(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(REGLAGES, user_input or self.config_entry.options),
            errors=errors,
        )
