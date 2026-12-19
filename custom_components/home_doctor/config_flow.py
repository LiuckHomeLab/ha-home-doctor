"""Config flow per Home Doctor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
    CONF_BACKUP_ENABLED,
    CONF_BACKUP_MAX_AGE_DAYS,
    CONF_BACKUP_MIN_RETENTION_COPIES,
    CONF_BACKUP_OFFSITE_REQUIRED,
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
    CONF_SYSTEM_CPU_ENTITY,
    CONF_SYSTEM_CPU_THRESHOLD,
    CONF_SYSTEM_DISK_CRITICAL,
    CONF_SYSTEM_DISK_ENTITY,
    CONF_SYSTEM_DISK_THRESHOLD,
    CONF_SYSTEM_RAM_ENTITY,
    CONF_SYSTEM_RAM_THRESHOLD,
    CONF_SYSTEM_RESOURCES_ENABLED,
    CONF_SYSTEM_SUSTAIN_MINUTES,
    CONF_SYSTEM_TEMPERATURE_ENTITY,
    CONF_SYSTEM_TEMPERATURE_THRESHOLD,
    CONF_HEALTH_CHECK_ENABLED,
    CONF_SETUP_CHECK_ENABLED,
    DEFAULT_HEALTH_CHECK_ENABLED,
    DEFAULT_SETUP_CHECK_ENABLED,
    DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED,
    DEFAULT_BACKUP_ENABLED,
    DEFAULT_BACKUP_MAX_AGE_DAYS,
    DEFAULT_BACKUP_MIN_RETENTION_COPIES,
    DEFAULT_BACKUP_OFFSITE_REQUIRED,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_STALE_AUTOMATION_DAYS,
    DEFAULT_UNAVAILABLE_HOURS,
    DEFAULT_MARKETPLACE_UNUSED_ENABLED,
    DEFAULT_UNUSED_INTEGRATIONS_ENABLED,
    DEFAULT_UPDATE_DAYS,
    DEFAULT_WEEKLY_REPORT_DAY,
    DEFAULT_WEEKLY_REPORT_TIME,
    DEFAULT_SYSTEM_CPU_THRESHOLD,
    DEFAULT_SYSTEM_DISK_CRITICAL,
    DEFAULT_SYSTEM_DISK_THRESHOLD,
    DEFAULT_SYSTEM_RAM_THRESHOLD,
    DEFAULT_SYSTEM_RESOURCES_ENABLED,
    DEFAULT_SYSTEM_SUSTAIN_MINUTES,
    DEFAULT_SYSTEM_TEMPERATURE_THRESHOLD,
    DOMAIN,
    DOMAIN_HOURS_OPTIONS,
)


def _number(minimo, massimo, unita):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimo, max=massimo, step=1, unit_of_measurement=unita
        )
    )


def _optional_entity(defaults: dict[str, Any], chiave: str):
    """Entity selector opzionale: vuoto = auto-rilevamento."""
    if defaults.get(chiave):
        return vol.Optional(
            chiave, description={"suggested_value": defaults[chiave]}
        )
    return vol.Optional(chiave)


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
            vol.Required(
                CONF_BACKUP_ENABLED,
                default=defaults.get(
                    CONF_BACKUP_ENABLED, DEFAULT_BACKUP_ENABLED
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_BACKUP_MAX_AGE_DAYS,
                default=defaults.get(
                    CONF_BACKUP_MAX_AGE_DAYS, DEFAULT_BACKUP_MAX_AGE_DAYS
                ),
            ): _number(0, 365, "giorni"),
            vol.Required(
                CONF_BACKUP_OFFSITE_REQUIRED,
                default=defaults.get(
                    CONF_BACKUP_OFFSITE_REQUIRED,
                    DEFAULT_BACKUP_OFFSITE_REQUIRED,
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_BACKUP_MIN_RETENTION_COPIES,
                default=defaults.get(
                    CONF_BACKUP_MIN_RETENTION_COPIES,
                    DEFAULT_BACKUP_MIN_RETENTION_COPIES,
                ),
            ): _number(0, 365, "copie"),
            vol.Required(
                CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
                default=defaults.get(
                    CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
                    DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED,
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_SETUP_CHECK_ENABLED,
                default=defaults.get(
                    CONF_SETUP_CHECK_ENABLED, DEFAULT_SETUP_CHECK_ENABLED
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_HEALTH_CHECK_ENABLED,
                default=defaults.get(
                    CONF_HEALTH_CHECK_ENABLED,
                    DEFAULT_HEALTH_CHECK_ENABLED
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_SYSTEM_RESOURCES_ENABLED,
                default=defaults.get(
                    CONF_SYSTEM_RESOURCES_ENABLED,
                    DEFAULT_SYSTEM_RESOURCES_ENABLED,
                ),
            ): selector.BooleanSelector(),
            _optional_entity(defaults, CONF_SYSTEM_CPU_ENTITY): (
                selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                )
            ),
            _optional_entity(defaults, CONF_SYSTEM_RAM_ENTITY): (
                selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                )
            ),
            _optional_entity(defaults, CONF_SYSTEM_DISK_ENTITY): (
                selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                )
            ),
            _optional_entity(defaults, CONF_SYSTEM_TEMPERATURE_ENTITY): (
                selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                )
            ),
            vol.Required(
                CONF_SYSTEM_CPU_THRESHOLD,
                default=defaults.get(
                    CONF_SYSTEM_CPU_THRESHOLD, DEFAULT_SYSTEM_CPU_THRESHOLD
                ),
            ): _number(50, 100, "%"),
            vol.Required(
                CONF_SYSTEM_RAM_THRESHOLD,
                default=defaults.get(
                    CONF_SYSTEM_RAM_THRESHOLD, DEFAULT_SYSTEM_RAM_THRESHOLD
                ),
            ): _number(50, 100, "%"),
            vol.Required(
                CONF_SYSTEM_DISK_THRESHOLD,
                default=defaults.get(
                    CONF_SYSTEM_DISK_THRESHOLD, DEFAULT_SYSTEM_DISK_THRESHOLD
                ),
            ): _number(50, 100, "%"),
            vol.Required(
                CONF_SYSTEM_DISK_CRITICAL,
                default=defaults.get(
                    CONF_SYSTEM_DISK_CRITICAL, DEFAULT_SYSTEM_DISK_CRITICAL
                ),
            ): _number(50, 100, "%"),
            vol.Required(
                CONF_SYSTEM_TEMPERATURE_THRESHOLD,
                default=defaults.get(
                    CONF_SYSTEM_TEMPERATURE_THRESHOLD,
                    DEFAULT_SYSTEM_TEMPERATURE_THRESHOLD,
                ),
            ): _number(40, 120, "°C"),
            vol.Required(
                CONF_SYSTEM_SUSTAIN_MINUTES,
                default=defaults.get(
                    CONF_SYSTEM_SUSTAIN_MINUTES,
                    DEFAULT_SYSTEM_SUSTAIN_MINUTES,
                ),
            ): _number(0, 120, "minuti"),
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
        CONF_BACKUP_ENABLED: user_input.get(
            CONF_BACKUP_ENABLED, DEFAULT_BACKUP_ENABLED
        ),
        CONF_BACKUP_MAX_AGE_DAYS: user_input.get(
            CONF_BACKUP_MAX_AGE_DAYS, DEFAULT_BACKUP_MAX_AGE_DAYS
        ),
        CONF_BACKUP_OFFSITE_REQUIRED: user_input.get(
            CONF_BACKUP_OFFSITE_REQUIRED, DEFAULT_BACKUP_OFFSITE_REQUIRED
        ),
        CONF_BACKUP_MIN_RETENTION_COPIES: user_input.get(
            CONF_BACKUP_MIN_RETENTION_COPIES,
            DEFAULT_BACKUP_MIN_RETENTION_COPIES,
        ),
        CONF_BACKUP_EMERGENCY_KIT_CONFIRMED: user_input.get(
            CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
            DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED,
        ),
        CONF_SETUP_CHECK_ENABLED: user_input.get(
            CONF_SETUP_CHECK_ENABLED, DEFAULT_SETUP_CHECK_ENABLED
        ),
        CONF_HEALTH_CHECK_ENABLED: user_input.get(
            CONF_HEALTH_CHECK_ENABLED, DEFAULT_HEALTH_CHECK_ENABLED
        ),
        CONF_SYSTEM_RESOURCES_ENABLED: user_input.get(
            CONF_SYSTEM_RESOURCES_ENABLED, DEFAULT_SYSTEM_RESOURCES_ENABLED
        ),
        CONF_SYSTEM_CPU_ENTITY: user_input.get(CONF_SYSTEM_CPU_ENTITY),
        CONF_SYSTEM_RAM_ENTITY: user_input.get(CONF_SYSTEM_RAM_ENTITY),
        CONF_SYSTEM_DISK_ENTITY: user_input.get(CONF_SYSTEM_DISK_ENTITY),
        CONF_SYSTEM_TEMPERATURE_ENTITY: user_input.get(
            CONF_SYSTEM_TEMPERATURE_ENTITY
        ),
        CONF_SYSTEM_CPU_THRESHOLD: user_input.get(
            CONF_SYSTEM_CPU_THRESHOLD, DEFAULT_SYSTEM_CPU_THRESHOLD
        ),
        CONF_SYSTEM_RAM_THRESHOLD: user_input.get(
            CONF_SYSTEM_RAM_THRESHOLD, DEFAULT_SYSTEM_RAM_THRESHOLD
        ),
        CONF_SYSTEM_DISK_THRESHOLD: user_input.get(
            CONF_SYSTEM_DISK_THRESHOLD, DEFAULT_SYSTEM_DISK_THRESHOLD
        ),
        CONF_SYSTEM_DISK_CRITICAL: user_input.get(
            CONF_SYSTEM_DISK_CRITICAL, DEFAULT_SYSTEM_DISK_CRITICAL
        ),
        CONF_SYSTEM_TEMPERATURE_THRESHOLD: user_input.get(
            CONF_SYSTEM_TEMPERATURE_THRESHOLD,
            DEFAULT_SYSTEM_TEMPERATURE_THRESHOLD,
        ),
        CONF_SYSTEM_SUSTAIN_MINUTES: user_input.get(
            CONF_SYSTEM_SUSTAIN_MINUTES, DEFAULT_SYSTEM_SUSTAIN_MINUTES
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
