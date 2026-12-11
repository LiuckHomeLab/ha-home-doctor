"""Coordinator Home Doctor: raccoglie gli stati e rileva i problemi."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .checks import detect_problems, punteggio_salute
from .const import (
    CONF_BATTERY_THRESHOLD,
    CONF_EXCLUDED_ENTITIES,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_TARGETS,
    CONF_STALE_AUTOMATION_DAYS,
    CONF_UNAVAILABLE_HOURS,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_REFRESH_MINUTES,
    DEFAULT_STALE_AUTOMATION_DAYS,
    DEFAULT_UNAVAILABLE_HOURS,
    DOMAIN,
    build_notification,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1


class HomeDoctorCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Controlla periodicamente la salute della casa.

    Persiste in Store: first_seen (da quando un'entita' e' unavailable/
    unknown) e le chiavi dei problemi gia' notificati, per avvisare
    solo dei problemi nuovi.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=datetime.timedelta(minutes=DEFAULT_REFRESH_MINUTES),
        )
        self.entry = entry
        self._store: Store = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._first_seen: dict[str, str] = {}
        self._notified: set[str] = set()
        self._store_loaded = False

    def _option(self, key: str, default: Any) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    async def async_load_store(self) -> None:
        stored = await self._store.async_load() or {}
        self._first_seen = stored.get("first_seen", {})
        self._notified = set(stored.get("notified", []))
        self._store_loaded = True

    async def _async_save_store(self) -> None:
        await self._store.async_save(
            {"first_seen": self._first_seen, "notified": sorted(self._notified)}
        )

    @callback
    def async_track_state_changes(self) -> None:
        """Registra subito le transizioni a unavailable/unknown."""

        @callback
        def _on_state_changed(event: Event) -> None:
            new_state = event.data.get("new_state")
            if new_state is None:
                return
            if new_state.state in ("unavailable", "unknown"):
                chiave = f"{new_state.state}:{new_state.entity_id}"
                # Semina da last_changed: se l'entita' era gia' offline
                # da giorni, la durata reale non riparte da adesso.
                inizio = new_state.last_changed or dt_util.utcnow()
                esistente = self._first_seen.get(chiave)
                if esistente is None or inizio.isoformat() < esistente:
                    self._first_seen[chiave] = inizio.isoformat()

        self.entry.async_on_unload(
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, _on_state_changed)
        )

    def _collect_states(self) -> list[dict[str, Any]]:
        entity_reg = er.async_get(self.hass)
        device_reg = dr.async_get(self.hass)
        states: list[dict[str, Any]] = []
        for state in self.hass.states.async_all():
            reg_entry = entity_reg.async_get(state.entity_id)
            if reg_entry is not None and reg_entry.platform == DOMAIN:
                continue  # non controllare noi stessi
            device_id = reg_entry.device_id if reg_entry else None
            device_name = None
            if device_id:
                device = device_reg.async_get(device_id)
                if device:
                    device_name = device.name_by_user or device.name
            created_at = getattr(reg_entry, "created_at", None) if reg_entry else None
            states.append(
                {
                    "entity_id": state.entity_id,
                    "state": state.state,
                    "attributes": dict(state.attributes),
                    "last_changed": state.last_changed,
                    "device_id": device_id,
                    "device_name": device_name,
                    "created_at": created_at,
                }
            )
        return states

    async def _async_update_data(self) -> dict[str, Any]:
        if not self._store_loaded:
            await self.async_load_store()
        now = dt_util.utcnow()
        problems, self._first_seen = detect_problems(
            self._collect_states(),
            now,
            unavailable_hours=float(
                self._option(CONF_UNAVAILABLE_HOURS, DEFAULT_UNAVAILABLE_HOURS)
            ),
            battery_threshold=float(
                self._option(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD)
            ),
            stale_automation_days=int(
                self._option(
                    CONF_STALE_AUTOMATION_DAYS, DEFAULT_STALE_AUTOMATION_DAYS
                )
            ),
            excluded_entities=set(self._option(CONF_EXCLUDED_ENTITIES, [])),
            first_seen=self._first_seen,
        )

        chiavi = {p["key"] for p in problems}
        nuovi = [p for p in problems if p["key"] not in self._notified]
        # Dimentica i problemi risolti: se ricompaiono, rinotifica.
        self._notified &= chiavi
        if nuovi and self._option(CONF_NOTIFY_ENABLED, False):
            targets = self._option(CONF_NOTIFY_TARGETS, [])
            if targets:
                title, message = build_notification(nuovi)
                await self.hass.services.async_call(
                    "notify",
                    "send_message",
                    {"title": title, "message": message},
                    target={"entity_id": targets},
                    blocking=True,
                )
                self._notified |= {p["key"] for p in nuovi}
        await self._async_save_store()

        per_tipo: dict[str, int] = {}
        per_gravita: dict[str, int] = {}
        for p in problems:
            per_tipo[p["tipo"]] = per_tipo.get(p["tipo"], 0) + 1
            per_gravita[p["gravita"]] = per_gravita.get(p["gravita"], 0) + 1
        return {
            "problemi": problems,
            "conteggi_tipo": per_tipo,
            "conteggi_gravita": per_gravita,
            "ultimo_controllo": now.isoformat(),
            "punteggio_salute": punteggio_salute(problems),
        }
