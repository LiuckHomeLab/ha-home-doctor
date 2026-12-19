"""Diagnostica Home Doctor: setup, health check e backup.

Solo dati gia' filtrati (whitelist chiavi config, nessun segreto).
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    data = (coordinator.data if coordinator else None) or {}
    return {
        "punteggio_salute": data.get("punteggio_salute"),
        "ultimo_controllo": data.get("ultimo_controllo"),
        "conteggi_tipo": data.get("conteggi_tipo", {}),
        "setup_checklist": data.get("setup_checklist", []),
        "health_check": data.get("health_check", {}),
        "backup": data.get("backup", {}),
        "risorse_sistema": data.get("risorse_sistema", {}),
    }
