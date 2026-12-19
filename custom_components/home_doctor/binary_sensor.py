"""Binary sensor problemi presenti Home Doctor."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
        ProblemiPresentiBinarySensor(coordinator, entry),
        SetupIncompletoBinarySensor(coordinator, entry),
        HealthCheckBinarySensor(coordinator, entry),
    ])


class ProblemiPresentiBinarySensor(
    CoordinatorEntity[HomeDoctorCoordinator], BinarySensorEntity
):
    """On se c'e' almeno un problema rilevato."""

    _attr_has_entity_name = True
    _attr_name = "Problemi presenti"
    _attr_icon = "mdi:heart-pulse"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    _attr_suggested_object_id = "problemi_presenti"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_problemi_presenti"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Home Doctor",
            manufacturer="Home Doctor",
            model="Controllo salute casa",
        )

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("problemi"))


class _HomeDoctorBinarySensor(
    CoordinatorEntity[HomeDoctorCoordinator], BinarySensorEntity
):
    """Base comune dei binary sensor setup/health (stesso dispositivo)."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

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


class SetupIncompletoBinarySensor(_HomeDoctorBinarySensor):
    """On se restano voci setup da configurare di gravita' media/alta."""

    _attr_name = "Setup incompleto"
    _attr_icon = "mdi:clipboard-alert-outline"
    _attr_suggested_object_id = "setup_incompleto"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "setup_incompleto")

    @property
    def is_on(self) -> bool:
        checklist = (self.coordinator.data or {}).get("setup_checklist", [])
        return any(
            voce.get("stato") == "da_configurare"
            and voce.get("gravita") in ("alta", "media")
            for voce in checklist
        )


class HealthCheckBinarySensor(_HomeDoctorBinarySensor):
    """On se l'health check post-aggiornamento trova problemi."""

    _attr_name = "Health check problemi"
    _attr_icon = "mdi:heart-pulse"
    _attr_suggested_object_id = "health_check_problemi"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "health_check_problemi")

    @property
    def is_on(self) -> bool:
        esito = (self.coordinator.data or {}).get("health_check", {})
        return bool(esito.get("problemi"))
