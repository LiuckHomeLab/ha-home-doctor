"""Sensore problemi Home Doctor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HomeDoctorCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HomeDoctorCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        ProblemiSensor(coordinator, entry),
        SetupSensor(coordinator, entry),
        HealthSensor(coordinator, entry),
    ])


class ProblemiSensor(CoordinatorEntity[HomeDoctorCoordinator], SensorEntity):
    """Numero di problemi rilevati, con elenco completo negli attributi."""

    _attr_has_entity_name = True
    _attr_name = "Problemi"
    _attr_icon = "mdi:stethoscope"
    _attr_native_unit_of_measurement = "problemi"

    _attr_suggested_object_id = "problemi"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_problemi"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Home Doctor",
            manufacturer="Home Doctor",
            model="Controllo salute casa",
        )

    @property
    def native_value(self) -> int:
        return len((self.coordinator.data or {}).get("problemi", []))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        return {
            "problemi": data.get("problemi", []),
            "conteggi_tipo": data.get("conteggi_tipo", {}),
            "conteggi_gravita": data.get("conteggi_gravita", {}),
            "ultimo_controllo": data.get("ultimo_controllo"),
            "punteggio_salute": data.get("punteggio_salute"),
            "problemi_ignorati": data.get("problemi_ignorati", []),
            "storico_punteggio": data.get("storico_punteggio", []),
            "risorse_sistema": data.get("risorse_sistema", {}),
            "backup": data.get("backup", {}),
            "setup_checklist": data.get("setup_checklist", []),
            "health_check": data.get("health_check", {}),
        }
