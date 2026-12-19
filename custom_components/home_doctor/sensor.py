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


class _HomeDoctorSensor(CoordinatorEntity[HomeDoctorCoordinator], SensorEntity):
    """Base comune dei sensori setup/health (stesso dispositivo)."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry, suffix: str
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Home Doctor",
            manufacturer="Home Doctor",
            model="Controllo salute casa",
        )


class SetupSensor(_HomeDoctorSensor):
    """Voci del setup guidato ancora da configurare."""

    _attr_name = "Setup da completare"
    _attr_icon = "mdi:clipboard-check-outline"
    _attr_native_unit_of_measurement = "voci"
    _attr_suggested_object_id = "setup_da_completare"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "setup_da_completare")

    @property
    def _checklist(self) -> list[dict[str, Any]]:
        return (self.coordinator.data or {}).get("setup_checklist", [])

    @property
    def native_value(self) -> int:
        return sum(
            1 for voce in self._checklist
            if voce.get("stato") == "da_configurare"
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        checklist = self._checklist
        return {
            "checklist": checklist,
            "da_configurare": sum(
                1 for voce in checklist
                if voce.get("stato") == "da_configurare"
            ),
            "non_verificabili": sum(
                1 for voce in checklist
                if voce.get("stato") == "non_verificabile"
            ),
            "ok": sum(
                1 for voce in checklist if voce.get("stato") == "ok"
            ),
        }


class HealthSensor(_HomeDoctorSensor):
    """Problemi trovati dall'health check post-aggiornamento."""

    _attr_name = "Health check"
    _attr_icon = "mdi:heart-pulse"
    _attr_native_unit_of_measurement = "problemi"
    _attr_suggested_object_id = "health_check"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "health_check")

    @property
    def _esito(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get("health_check", {})

    @property
    def native_value(self) -> int:
        return int(self._esito.get("problemi") or 0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        esito = self._esito
        return {
            "ok": bool(esito.get("ok", True)),
            "sezioni": esito.get("sezioni", {}),
            "limiti": esito.get("limiti", []),
        }
