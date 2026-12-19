"""Pulsanti Home Doctor: controllo immediato e notifica di prova."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NOTIFY_TARGETS, DOMAIN, build_notification
from .coordinator import HomeDoctorCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HomeDoctorCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            ControlloOraButton(coordinator, entry),
            NotificaProvaButton(coordinator, entry),
            ReportProvaButton(coordinator, entry),
            HealthCheckButton(coordinator, entry),
        ]
    )


class _HomeDoctorButton(
    CoordinatorEntity[HomeDoctorCoordinator], ButtonEntity
):
    _attr_has_entity_name = True

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry, suffix: str
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Home Doctor",
            manufacturer="Home Doctor",
            model="Controllo salute casa",
        )


class ControlloOraButton(_HomeDoctorButton):
    """Esegue subito un controllo, senza aspettare il refresh periodico."""

    _attr_name = "Controllo ora"
    _attr_icon = "mdi:stethoscope"

    _attr_suggested_object_id = "controllo_ora"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "controllo_ora")

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()


class NotificaProvaButton(_HomeDoctorButton):
    """Invia ai destinatari configurati il riepilogo dei problemi attuali."""

    _attr_name = "Notifica di prova"
    _attr_icon = "mdi:bell-ring-outline"

    _attr_suggested_object_id = "notifica_prova"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "notifica_prova")

    async def async_press(self) -> None:
        targets = self._entry.options.get(
            CONF_NOTIFY_TARGETS, self._entry.data.get(CONF_NOTIFY_TARGETS, [])
        )
        if not targets:
            return
        problemi = (self.coordinator.data or {}).get("problemi", [])
        if problemi:
            title, message = build_notification(problemi)
        else:
            title, message = "🩺 Home Doctor", "Nessun problema rilevato 🎉"
        await self.hass.services.async_call(
            "notify",
            "send_message",
            {"title": title, "message": message},
            target={"entity_id": targets},
            blocking=True,
        )


class ReportProvaButton(_HomeDoctorButton):
    """Invia subito il report settimanale ai destinatari configurati."""

    _attr_name = "Report di prova"
    _attr_icon = "mdi:calendar-week"

    _attr_suggested_object_id = "report_prova"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "report_prova")

    async def async_press(self) -> None:
        problemi = (self.coordinator.data or {}).get("problemi", [])
        await self.coordinator.async_send_weekly_report(problemi)


class HealthCheckButton(_HomeDoctorButton):
    """Riesegue subito setup guidato + health check (scan completa)."""

    _attr_name = "Health check ora"
    _attr_icon = "mdi:heart-pulse"
    _attr_suggested_object_id = "health_check_ora"

    def __init__(
        self, coordinator: HomeDoctorCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "health_check_ora")

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
