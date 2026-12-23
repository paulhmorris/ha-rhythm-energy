"""Config flow for the Rhythm Energy integration."""

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import RhythmAuthError, RhythmClient, RhythmError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)


class RhythmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Rhythm Energy."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for credentials, on first setup and when they stop working."""
        errors: dict[str, str] = {}
        if user_input is not None:
            client = RhythmClient(
                async_create_clientsession(self.hass),
                user_input[CONF_EMAIL],
                user_input[CONF_PASSWORD],
            )
            try:
                await client.login()
                customer = await client.get_customer()
            except RhythmAuthError:
                errors["base"] = "invalid_auth"
            except RhythmError as err:
                _LOGGER.warning("Could not connect to Rhythm: %s", err)
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(customer.id)
                if self.source == SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="wrong_account")
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data=user_input
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_EMAIL], data=user_input
                )

        suggested = user_input
        if suggested is None and self.source == SOURCE_REAUTH:
            suggested = {CONF_EMAIL: self._get_reauth_entry().data[CONF_EMAIL]}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SCHEMA, suggested),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle rejected credentials."""
        return await self.async_step_user()
