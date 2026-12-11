"""Config flow per Home Doctor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_BATTERY_THRESHOLD,
    CONF_EXCLUDED_ENTITIES,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_TARGETS,
    CONF_STALE_AUTOMATION_DAYS,
    CONF_UNAVAILABLE_HOURS,
    CONF_MARKETPLACE_UNUSED_ENABLED,
    CONF_UNUSED_INTEGRATIONS_ENABLED,
    CONF_UPDATE_DAYS,
    CONF_WEEKLY_REPORT_DAY,
    CONF_WEEKLY_REPORT_ENABLED,
    CONF_WEEKLY_REPORT_TIME,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_STALE_AUTOMATION_DAYS,
    DEFAULT_UNAVAILABLE_HOURS,
    DEFAULT_MARKETPLACE_UNUSED_ENABLED,
    DEFAULT_UNUSED_INTEGRATIONS_ENABLED,
    DEFAULT_UPDATE_DAYS,
    DEFAULT_WEEKLY_REPORT_DAY,
    DEFAULT_WEEKLY_REPORT_TIME,
    DOMAIN,
    DOMAIN_HOURS_OPTIONS,
)


def _number(minimo, massimo, unita):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimo, max=massimo, step=1, unit_of_measurement=unita
        )
    )


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_UNAVAILABLE_HOURS,
                default=defaults.get(
                    CONF_UNAVAILABLE_HOURS, DEFAULT_UNAVAILABLE_HOURS
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=720, step=1, unit_of_measurement="h"
                )
            ),
            vol.Required(
                CONF_BATTERY_THRESHOLD,
                default=defaults.get(
                    CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=100, step=1, unit_of_measurement="%"
                )
            ),
            vol.Required(
                CONF_STALE_AUTOMATION_DAYS,
                default=defaults.get(
                    CONF_STALE_AUTOMATION_DAYS, DEFAULT_STALE_AUTOMATION_DAYS
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=3650, step=1, unit_of_measurement="giorni"
                )
            ),
            vol.Optional(
                CONF_EXCLUDED_ENTITIES,
                default=defaults.get(CONF_EXCLUDED_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(multiple=True)
            ),
            vol.Required(
                CONF_NOTIFY_ENABLED,
                default=defaults.get(CONF_NOTIFY_ENABLED, False),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_NOTIFY_TARGETS,
                default=defaults.get(CONF_NOTIFY_TARGETS, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="notify", multiple=True)
            ),
            vol.Required(
                CONF_UNUSED_INTEGRATIONS_ENABLED,
                default=defaults.get(
                    CONF_UNUSED_INTEGRATIONS_ENABLED,
                    DEFAULT_UNUSED_INTEGRATIONS_ENABLED,
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_MARKETPLACE_UNUSED_ENABLED,
                default=defaults.get(
                    CONF_MARKETPLACE_UNUSED_ENABLED,
                    DEFAULT_MARKETPLACE_UNUSED_ENABLED,
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_UPDATE_DAYS,
                default=defaults.get(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS),
            ): _number(0, 365, "giorni"),
            vol.Required(
                CONF_WEEKLY_REPORT_ENABLED,
                default=defaults.get(CONF_WEEKLY_REPORT_ENABLED, False),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_WEEKLY_REPORT_DAY,
                default=str(
                    defaults.get(CONF_WEEKLY_REPORT_DAY, DEFAULT_WEEKLY_REPORT_DAY)
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=str(i), label=nome)
                        for i, nome in enumerate(
                            [
                                "Lunedì", "Martedì", "Mercoledì", "Giovedì",
                                "Venerdì", "Sabato", "Domenica",
                            ]
                        )
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_WEEKLY_REPORT_TIME,
                default=defaults.get(
                    CONF_WEEKLY_REPORT_TIME, DEFAULT_WEEKLY_REPORT_TIME
                ),
            ): selector.TimeSelector(),
            **{
                vol.Required(
                    chiave, default=defaults.get(chiave, 0)
                ): _number(0, 720, "h")
                for chiave in DOMAIN_HOURS_OPTIONS
            },
        }
    )


def _validate(user_input: dict[str, Any]) -> str | None:
    if (
        user_input.get(CONF_NOTIFY_ENABLED)
        or user_input.get(CONF_WEEKLY_REPORT_ENABLED)
    ) and not user_input.get(CONF_NOTIFY_TARGETS):
        return "notify_targets_required"
    return None


def _data(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_UNAVAILABLE_HOURS: user_input[CONF_UNAVAILABLE_HOURS],
        CONF_BATTERY_THRESHOLD: user_input[CONF_BATTERY_THRESHOLD],
        CONF_STALE_AUTOMATION_DAYS: user_input[CONF_STALE_AUTOMATION_DAYS],
        CONF_EXCLUDED_ENTITIES: user_input.get(CONF_EXCLUDED_ENTITIES, []),
        CONF_NOTIFY_ENABLED: user_input[CONF_NOTIFY_ENABLED],
        CONF_NOTIFY_TARGETS: user_input.get(CONF_NOTIFY_TARGETS, []),
        CONF_UNUSED_INTEGRATIONS_ENABLED: user_input.get(
            CONF_UNUSED_INTEGRATIONS_ENABLED,
            DEFAULT_UNUSED_INTEGRATIONS_ENABLED,
        ),
        CONF_MARKETPLACE_UNUSED_ENABLED: user_input.get(
            CONF_MARKETPLACE_UNUSED_ENABLED,
            DEFAULT_MARKETPLACE_UNUSED_ENABLED,
        ),
        CONF_UPDATE_DAYS: user_input.get(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS),
        CONF_WEEKLY_REPORT_ENABLED: user_input.get(
            CONF_WEEKLY_REPORT_ENABLED, False
        ),
        CONF_WEEKLY_REPORT_DAY: str(
            user_input.get(CONF_WEEKLY_REPORT_DAY, DEFAULT_WEEKLY_REPORT_DAY)
        ),
        CONF_WEEKLY_REPORT_TIME: str(
            user_input.get(CONF_WEEKLY_REPORT_TIME, DEFAULT_WEEKLY_REPORT_TIME)
        ),
        **{chiave: user_input.get(chiave, 0) for chiave in DOMAIN_HOURS_OPTIONS},
    }


class HomeDoctorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow: soglie, esclusioni e notifica."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            error = _validate(user_input)
            if error is None:
                return self.async_create_entry(
                    title="Home Doctor", data=_data(user_input)
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="user", data_schema=_schema({}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return HomeDoctorOptionsFlow(config_entry)


class HomeDoctorOptionsFlow(config_entries.OptionsFlow):
    """Options flow: stesse impostazioni del config flow."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = _validate(user_input)
            if error is None:
                return self.async_create_entry(title="", data=_data(user_input))
            errors["base"] = error
        defaults = {**self._entry.data, **self._entry.options}
        return self.async_show_form(
            step_id="init", data_schema=_schema(defaults), errors=errors
        )
