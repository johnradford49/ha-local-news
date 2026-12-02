"""Config flow for Local News & Alerts."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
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

from .api import InvalidPostcode, lookup_postcode
from .const import (
    CONF_COUNTRY,
    CONF_NEWS_DAYS,
    CONF_NEWS_QUERY,
    CONF_POSTCODE,
    CONF_RADIUS,
    CONF_REGION,
    CONF_SCAN_INTERVAL,
    CONF_TICKETMASTER_KEY,
    CONF_TOMTOM_KEY,
    CONF_TOWN,
    CONF_WARNING_REGION,
    DEFAULT_NEWS_DAYS,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MET_OFFICE_REGIONS,
    REGION_GUESS,
)

RADIUS_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=1, max=50, step=1, unit_of_measurement="km", mode=NumberSelectorMode.SLIDER)
)
INTERVAL_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=5, max=120, step=5, unit_of_measurement="min", mode=NumberSelectorMode.BOX)
)
DAYS_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=1, max=30, step=1, unit_of_measurement="days", mode=NumberSelectorMode.SLIDER)
)
SECRET_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
REGION_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[SelectOptionDict(value=k, label=v) for k, v in MET_OFFICE_REGIONS.items()],
        mode=SelectSelectorMode.DROPDOWN,
    )
)


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    """Drop empty strings and coerce numbers."""
    out = {k: (v.strip() if isinstance(v, str) else v) for k, v in user_input.items()}
    out = {k: v for k, v in out.items() if v not in ("", None)}
    for k in (CONF_RADIUS, CONF_SCAN_INTERVAL, CONF_NEWS_DAYS):
        if k in out:
            out[k] = int(out[k])
    return out


class LocalNewsConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = _clean(user_input)
            try:
                loc = await lookup_postcode(async_get_clientsession(self.hass), user_input[CONF_POSTCODE])
            except InvalidPostcode:
                errors[CONF_POSTCODE] = "invalid_postcode"
            except (aiohttp.ClientError, asyncio.TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(loc["postcode"].replace(" ", "").upper())
                self._abort_if_unique_id_configured()
                region_key = loc["region"] or loc["country"]
                options = {
                    CONF_RADIUS: user_input.get(CONF_RADIUS, DEFAULT_RADIUS),
                    CONF_WARNING_REGION: REGION_GUESS.get(region_key)
                    or REGION_GUESS.get(loc["country"], "UK"),
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                    CONF_NEWS_DAYS: DEFAULT_NEWS_DAYS,
                }
                for key in (CONF_TOMTOM_KEY, CONF_TICKETMASTER_KEY):
                    if key in user_input:
                        options[key] = user_input[key]
                return self.async_create_entry(
                    title=f"{loc['town'] or 'Local'} ({loc['postcode']})",
                    data={
                        CONF_POSTCODE: loc["postcode"],
                        CONF_LATITUDE: loc["latitude"],
                        CONF_LONGITUDE: loc["longitude"],
                        CONF_TOWN: loc["town"],
                        CONF_REGION: loc["region"],
                        CONF_COUNTRY: loc["country"],
                    },
                    options=options,
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_POSTCODE): str,
                vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS): RADIUS_SELECTOR,
                vol.Optional(CONF_TOMTOM_KEY): SECRET_SELECTOR,
                vol.Optional(CONF_TICKETMASTER_KEY): SECRET_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LocalNewsOptionsFlow()


class LocalNewsOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))

        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_RADIUS): RADIUS_SELECTOR,
                vol.Required(CONF_WARNING_REGION): REGION_SELECTOR,
                vol.Optional(CONF_NEWS_QUERY): str,
                vol.Required(CONF_NEWS_DAYS): DAYS_SELECTOR,
                vol.Required(CONF_SCAN_INTERVAL): INTERVAL_SELECTOR,
                vol.Optional(CONF_TOMTOM_KEY): SECRET_SELECTOR,
                vol.Optional(CONF_TICKETMASTER_KEY): SECRET_SELECTOR,
            }
        )
        suggested = {
            CONF_RADIUS: DEFAULT_RADIUS,
            CONF_WARNING_REGION: "UK",
            CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
            CONF_NEWS_DAYS: DEFAULT_NEWS_DAYS,
            **opts,
        }
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(schema, suggested)
        )
