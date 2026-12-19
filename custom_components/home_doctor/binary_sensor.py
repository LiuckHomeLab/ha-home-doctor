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
