"""Integrazione Home Doctor: segnala cosa non va in casa."""

from __future__ import annotations

import logging
import os

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (HomeAssistant, ServiceCall,
                                ServiceResponse, SupportsResponse)
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv

from .const import (
    CARD_URL,
    DOMAIN,
    FRONTEND_URL,
    FRONTEND_VERSION,
    PANEL_ELEMENT,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL,
    PANEL_URL_PATH,
)
from .coordinator import HomeDoctorCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Registra file statici, card Lovelace e pannello in sidebar."""
    if "frontend" not in hass.config.components or "http" not in hass.config.components:
        return
    try:
        from homeassistant.components.frontend import (
            add_extra_js_url,
            async_register_built_in_panel,
        )
        from homeassistant.components.http import StaticPathConfig

        frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
        await hass.http.async_register_static_paths(
            [StaticPathConfig(FRONTEND_URL, frontend_dir, False)]
        )
        add_extra_js_url(hass, f"{CARD_URL}?v={FRONTEND_VERSION}")
        try:
            async_register_built_in_panel(
                hass,
                component_name="custom",
                sidebar_title=PANEL_TITLE,
                sidebar_icon=PANEL_ICON,
                frontend_url_path=PANEL_URL_PATH,
                config={
                    "_panel_custom": {
                        "name": PANEL_ELEMENT,
                        "module_url": f"{PANEL_URL}?v={FRONTEND_VERSION}",
                        "embed_iframe": False,
                        "trust_external": False,
                    }
                },
                require_admin=True,
            )
        except ValueError:
            # Pannello gia' registrato (reload/seconda entry): va bene.
            _LOGGER.debug("Pannello Home Doctor gia' registrato")
    except Exception:  # noqa: BLE001 - pannello/card sono opzionali
        _LOGGER.exception("Registrazione frontend Home Doctor fallita")


def _coordinator(hass: HomeAssistant) -> HomeDoctorCoordinator | None:
    coordinators = list(hass.data.get(DOMAIN, {}).values())
    return coordinators[0] if coordinators else None


async def _require_admin(hass: HomeAssistant, call: ServiceCall) -> None:
    """Home Doctor è solo admin anche lato server, non solo pannello."""
    user_id = call.context.user_id
    user = await hass.auth.async_get_user(user_id) if user_id else None
    if user is None or not user.is_admin:
        raise Unauthorized


async def _async_ignora_problema(hass: HomeAssistant, call: ServiceCall) -> None:
    await _require_admin(hass, call)
    coordinator = _coordinator(hass)
    if coordinator is not None:
        await coordinator.async_ignore_problem(
            str(call.data.get("chiave", "")), int(call.data.get("giorni", 30))
        )


async def _async_ripristina_problema(
    hass: HomeAssistant, call: ServiceCall
) -> None:
    await _require_admin(hass, call)
    coordinator = _coordinator(hass)
    if coordinator is not None:
        await coordinator.async_restore_problem(str(call.data.get("chiave", "")))


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    await _async_register_frontend(hass)
    async def _ignora(call: ServiceCall) -> None:
        await _async_ignora_problema(hass, call)

    async def _ripristina(call: ServiceCall) -> None:
        await _async_ripristina_problema(hass, call)

    async def _disinstalla(call: ServiceCall) -> None:
        await _require_admin(hass, call)
        coordinator = _coordinator(hass)
        if coordinator is not None:
            await coordinator.async_uninstall_marketplace(
                str(call.data.get("chiave", "")), call.context.user_id
            )

    hass.services.async_register(DOMAIN, "ignora_problema", _ignora)
    hass.services.async_register(DOMAIN, "ripristina_problema", _ripristina)
    hass.services.async_register(
        DOMAIN, "disinstalla_marketplace", _disinstalla
    )

    async def _ricarica(call: ServiceCall) -> None:
        await _require_admin(hass, call)
        coordinator = _coordinator(hass)
        if coordinator is not None:
            await coordinator.async_reload_integration(
                str(call.data.get("chiave", "")), call.context.user_id
            )

    hass.services.async_register(
        DOMAIN, "ricarica_integrazione", _ricarica
    )

    async def _setup_checklist(call: ServiceCall) -> ServiceResponse:
        await _require_admin(hass, call)
        coordinator = _coordinator(hass)
        if coordinator is None:
            return {"checklist": []}
        await coordinator.async_refresh()
        voci = (coordinator.data or {}).get("setup_checklist", [])
        return {"checklist": voci,
                "da_configurare": sum(
                    1 for v in voci
                    if v.get("stato") == "da_configurare")}

    async def _health_check(call: ServiceCall) -> ServiceResponse:
        await _require_admin(hass, call)
        coordinator = _coordinator(hass)
        if coordinator is None:
            return {"ok": True, "problemi": 0, "sezioni": {},
                    "limiti": ["Home Doctor non configurato."]}
        await coordinator.async_refresh()
        return (coordinator.data or {}).get("health_check", {})

    hass.services.async_register(
        DOMAIN, "setup_checklist", _setup_checklist,
        supports_response=SupportsResponse.ONLY)
    hass.services.async_register(
        DOMAIN, "health_check", _health_check,
        supports_response=SupportsResponse.ONLY)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configura l'integrazione da una config entry."""
    await _async_register_frontend(hass)
    coordinator = HomeDoctorCoordinator(hass, entry)
    await coordinator.async_load_store()
    coordinator.async_track_state_changes()
    coordinator.async_schedule_startup_refresh()
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        if not hass.data[DOMAIN]:
            try:
                from homeassistant.components.frontend import async_remove_panel

                async_remove_panel(hass, PANEL_URL_PATH)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Rimozione pannello Home Doctor non riuscita")
    return unload_ok
