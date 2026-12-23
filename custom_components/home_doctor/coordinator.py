"""Coordinator Home Doctor: raccoglie gli stati e rileva i problemi."""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import json
import logging
import os
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .checks import (
    aggiorna_storico_punteggio,
    arricchisci_problemi,
    detect_backup_problems,
    diagnostica_backup,
    estrai_retention,
    valuta_baseline,
    detect_battery_drain,
    detect_broken_references,
    detect_integration_errors,
    detect_marketplace_unused,
    detect_pending_updates,
    detect_problems,
    detect_system_resources,
    detect_unused_integrations,
    filter_ignored,
    health_check,
    health_problems,
    setup_checklist,
    setup_problems,
    punteggio_salute,
    ricarica_integrazione_sicura,
    resolve_system_detail_sensors,
    resolve_system_sensors,
    sort_problems,
    update_battery_history,
    update_resource_history,
)
from .const import (
    CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
    CONF_BACKUP_ENABLED,
    CONF_BACKUP_MAX_AGE_DAYS,
    CONF_BACKUP_MIN_RETENTION_COPIES,
    CONF_BACKUP_OFFSITE_REQUIRED,
    CONF_BATTERY_THRESHOLD,
    CONF_EXCLUDED_ENTITIES,
    CONF_HEALTH_CHECK_ENABLED,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_TARGETS,
    CONF_SETUP_CHECK_ENABLED,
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
    DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED,
    DEFAULT_BACKUP_ENABLED,
    DEFAULT_BACKUP_MAX_AGE_DAYS,
    DEFAULT_BACKUP_MIN_RETENTION_COPIES,
    DEFAULT_BACKUP_OFFSITE_REQUIRED,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_HEALTH_CHECK_ENABLED,
    DEFAULT_REFRESH_MINUTES,
    DEFAULT_SETUP_CHECK_ENABLED,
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
    build_notification,
    build_weekly_report,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1


class HomeDoctorCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Controlla periodicamente la salute della casa.

    Persiste in Store: first_seen (da quando un'entita' e' unavailable/
    unknown o un aggiornamento e' in attesa), chiavi gia' notificate,
    problemi ignorati/posticipati, storico livelli batteria, storico
    punteggio salute e ultimo report settimanale inviato.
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
        # Baseline persistente: chiavi dei problemi gia' noti.
        # None/non inizializzata = prima scansione in assoluto.
        self._baseline: set[str] = set()
        self._baseline_inizializzata = False
        self._ignored: dict[str, str | None] = {}
        self._battery_history: dict[str, list[list[Any]]] = {}
        self._score_history: list[dict[str, Any]] = []
        self._last_weekly_report: str | None = None
        self._resource_history: dict[str, Any] = {}
        self._system_sensors: dict[str, str] = {}
        self._store_loaded = False

    def _option(self, key: str, default: Any) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    @callback
    def async_schedule_startup_refresh(self) -> None:
        """Nuova scansione a HA avviato: la prima gira durante lo startup.

        Al riavvio Home Doctor può partire prima di altre integrazioni:
        le loro config entry risultano ancora not_loaded e domini attivi
        come Matter mancano, generando falsi positivi (Jarvis API/Cards,
        Meross, Matter Hub) che restano fino alla scansione successiva.
        A avvio completo si ricontrolla dopo 60 s, dando tempo anche
        alle integrazioni lente di finire il setup.
        """
        if self.hass.state is CoreState.running:
            return

        @callback
        def _refresh(_now: datetime.datetime) -> None:
            self.hass.async_create_task(self.async_request_refresh())

        @callback
        def _started(_hass: HomeAssistant) -> None:
            # _refresh deve restare una @callback: una lambda normale
            # viene eseguita in executor da async_call_later e
            # hass.async_create_task da lì è vietato (thread-safety).
            async_call_later(self.hass, 60, _refresh)

        async_at_started(self.hass, _started)

    async def async_load_store(self) -> None:
        stored = await self._store.async_load() or {}
        self._first_seen = stored.get("first_seen", {})
        self._notified = set(stored.get("notified", []))
        if "baseline_problemi" in stored:
            self._baseline = set(stored.get("baseline_problemi") or [])
            self._baseline_inizializzata = bool(
                stored.get("baseline_inizializzata")
            )
        elif stored:
            # Migrazione da versioni precedenti: le chiavi gia'
            # notificate diventano la baseline, cosi' l'aggiornamento
            # non rinotifica i problemi gia' noti.
            self._baseline = set(self._notified)
            self._baseline_inizializzata = True
        self._ignored = stored.get("ignored", {})
        self._battery_history = stored.get("battery_history", {})
        self._score_history = stored.get("score_history", [])
        self._last_weekly_report = stored.get("last_weekly_report")
        self._resource_history = stored.get("resource_history", {})
        self._store_loaded = True

    async def _async_save_store(self) -> None:
        await self._store.async_save(
            {
                "first_seen": self._first_seen,
                "notified": sorted(self._notified),
                "baseline_problemi": sorted(self._baseline),
                "baseline_inizializzata": self._baseline_inizializzata,
                "ignored": self._ignored,
                "battery_history": self._battery_history,
                "score_history": self._score_history,
                "last_weekly_report": self._last_weekly_report,
                "resource_history": self._resource_history,
            }
        )

    # --- problemi ignorati (servizi dal pannello) ---

    async def async_ignore_problem(self, chiave: str, giorni: int) -> None:
        """Posticipa (giorni>0) o ignora per sempre (giorni=0) un problema."""
        if giorni and giorni > 0:
            scadenza = dt_util.utcnow() + datetime.timedelta(days=giorni)
            self._ignored[chiave] = scadenza.isoformat()
        else:
            self._ignored[chiave] = None
        await self._async_save_store()
        await self.async_request_refresh()

    async def async_restore_problem(self, chiave: str) -> None:
        self._ignored.pop(chiave, None)
        await self._async_save_store()
        await self.async_request_refresh()

    async def async_uninstall_marketplace(
        self, chiave: str, user_id: str | None
    ) -> None:
        """Disinstalla dal Marketplace il pacchetto di un problema.

        Solo amministratori, solo problemi marketplace_unused ancora
        presenti con repository noto: la chiave viene rivalidata sui
        dati correnti, mai fidarsi del solo input del servizio.
        """
        from homeassistant.exceptions import HomeAssistantError

        from .marketplace import async_uninstall_repository

        user = (
            await self.hass.auth.async_get_user(user_id) if user_id else None
        )
        if user is None or not user.is_admin:
            raise HomeAssistantError(
                "Solo un amministratore può disinstallare dal Marketplace"
            )
        problemi = (self.data or {}).get("problemi", [])
        problema = next(
            (p for p in problemi if p.get("key") == chiave), None
        )
        repository = (problema or {}).get("marketplace_repository")
        if (
            problema is None
            or problema.get("tipo") != "marketplace_unused"
            or not repository
        ):
            raise HomeAssistantError(
                "Problema non più presente o pacchetto non "
                "disinstallabile da qui: ricontrolla e riprova"
            )
        await async_uninstall_repository(self.hass, user, repository)
        await self.async_refresh()

    async def async_reload_integration(
        self, chiave: str, user_id: str | None
    ) -> None:
        """Ricarica l'integrazione di un problema, solo se sicura.

        Solo amministratori, solo problemi integration_error ancora
        presenti la cui guida propone la ricarica, e solo se
        l'integrazione e' tuttora in errore di avvio (setup_error/
        setup_retry) e non e' un'integrazione di sistema: tutto
        rivalidato sui dati correnti, mai fidarsi del solo input.
        Dopo la ricarica ricontrolla subito, cosi' il pannello puo'
        mostrare l'esito della verifica.
        """
        from homeassistant.exceptions import HomeAssistantError

        user = (
            await self.hass.auth.async_get_user(user_id) if user_id else None
        )
        if user is None or not user.is_admin:
            raise HomeAssistantError(
                "Solo un amministratore può ricaricare un'integrazione"
            )
        problemi = (self.data or {}).get("problemi", [])
        problema = next(
            (p for p in problemi if p.get("key") == chiave), None
        )
        azioni = (problema or {}).get("actions") or []
        proposta = any(
            a.get("kind") == "reload_integration"
            and a.get("requires_confirmation")
            for a in azioni
            if isinstance(a, dict)
        )
        entry_id = (problema or {}).get("config_entry_id")
        if (
            problema is None
            or problema.get("tipo") != "integration_error"
            or not proposta
            or not entry_id
        ):
            raise HomeAssistantError(
                "Ricarica non disponibile per questo problema: "
                "ricontrolla e riprova"
            )
        entry = self.hass.config_entries.async_get_entry(entry_id)
        stato = (
            getattr(entry.state, "name", str(entry.state))
            if entry is not None else None
        )
        if (
            entry is None
            or entry.domain != problema.get("integration_domain")
            or entry.disabled_by is not None
            or not ricarica_integrazione_sicura(entry.domain, stato)
        ):
            raise HomeAssistantError(
                "L'integrazione non è più in uno stato ricaricabile "
                "in sicurezza: ricontrolla e riprova"
            )
        ricaricata = await self.hass.config_entries.async_reload(entry_id)
        await self.async_refresh()
        if not ricaricata:
            raise HomeAssistantError(
                "La ricarica non è riuscita: apri la pagina "
                "dell'integrazione per vedere cosa segnala"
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
                inizio = new_state.last_changed or dt_util.utcnow()
                esistente = self._first_seen.get(chiave)
                if esistente is None or inizio.isoformat() < esistente:
                    self._first_seen[chiave] = inizio.isoformat()
            # Campiona le risorse di sistema a ogni cambio: serve
            # per la persistenza CPU/RAM (il controllo gira ogni
            # 30 minuti, troppo rado per una finestra di 10 minuti).
            if self._system_sensors and new_state.entity_id in set(
                self._system_sensors.values()
            ):
                self._resource_history = update_resource_history(
                    self._resource_history,
                    [
                        {
                            "entity_id": new_state.entity_id,
                            "state": new_state.state,
                            "attributes": dict(new_state.attributes),
                        }
                    ],
                    dt_util.utcnow(),
                    self._system_sensors,
                )

        self.entry.async_on_unload(
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, _on_state_changed)
        )

        @callback
        def _sample_system_sensors(_now: datetime.datetime) -> None:
            # Un campione al minuto anche se il valore non cambia
            # (es. RAM ferma al 95%): senza, la finestra di
            # persistenza resterebbe scoperta.
            if not self._system_sensors:
                return
            states = []
            for entity_id in set(self._system_sensors.values()):
                state = self.hass.states.get(entity_id)
                if state is not None:
                    states.append(
                        {
                            "entity_id": entity_id,
                            "state": state.state,
                            "attributes": dict(state.attributes),
                        }
                    )
            if states:
                self._resource_history = update_resource_history(
                    self._resource_history,
                    states,
                    dt_util.utcnow(),
                    self._system_sensors,
                )

        self.entry.async_on_unload(
            async_track_time_interval(
                self.hass,
                _sample_system_sensors,
                datetime.timedelta(minutes=1),
            )
        )

    def _collect_states(self) -> list[dict[str, Any]]:
        entity_reg = er.async_get(self.hass)
        device_reg = dr.async_get(self.hass)
        states: list[dict[str, Any]] = []
        for state in self.hass.states.async_all():
            reg_entry = entity_reg.async_get(state.entity_id)
            if reg_entry is not None and reg_entry.platform == DOMAIN:
                continue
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
                    "platform": reg_entry.platform if reg_entry else None,
                    "config_entry_id": (
                        reg_entry.config_entry_id if reg_entry else None
                    ),
                    "created_at": created_at,
                }
            )
        return states

    def _known_entities(self, states: list[dict[str, Any]]) -> set[str]:
        known = {s["entity_id"] for s in states}
        try:
            entity_reg = er.async_get(self.hass)
            known |= set(entity_reg.entities.keys())
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Registry entita' non leggibile", exc_info=True)
        return known

    def _load_automation_configs_sync(self) -> list[dict[str, Any]]:
        """Legge automations.yaml (automazioni da UI/YAML standard).

        Le automazioni definite in package non sono in questo file e
        restano escluse dal controllo riferimenti (limite dichiarato).
        """
        path = self.hass.config.path("automations.yaml")
        if not os.path.exists(path):
            return []
        try:
            from homeassistant.util.yaml import load_yaml

            data = load_yaml(path)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("automations.yaml non leggibile", exc_info=True)
            return []
        if not isinstance(data, list):
            return []
        return [c for c in data if isinstance(c, dict)]

    async def _collect_automations(
        self, states: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Config automazioni abbinate alle entita' automation.*."""
        configs = await self.hass.async_add_executor_job(
            self._load_automation_configs_sync
        )
        per_id = {
            str(c["id"]): c for c in configs if c.get("id") is not None
        }
        automations: list[dict[str, Any]] = []
        visti_id: set[str] = set()
        for state in states:
            if not state["entity_id"].startswith("automation."):
                continue
            if state.get("attributes", {}).get("restored"):
                continue
            automation_id = state.get("attributes", {}).get("id")
            config = per_id.get(str(automation_id)) if automation_id else None
            if config is None:
                continue
            visti_id.add(str(automation_id))
            automations.append(
                {
                    "entity_id": state["entity_id"],
                    "nome": state["attributes"].get("friendly_name")
                    or config.get("alias")
                    or state["entity_id"],
                    "automation_id": str(automation_id),
                    "config": config,
                }
            )
        # Config senza entita' abbinata (id non esposto): controllale
        # comunque, senza entity_id.
        for automation_id, config in per_id.items():
            if automation_id not in visti_id:
                automations.append(
                    {
                        "entity_id": "",
                        "nome": config.get("alias") or f"Automazione {automation_id}",
                        "automation_id": automation_id,
                        "config": config,
                    }
                )
        return automations

    def _collect_config_entries(self) -> list[dict[str, Any]]:
        # Conteggi entita' registry per config entry (totale/abilitate/
        # disabilitate), per il controllo integrazioni inutilizzate.
        conteggi: dict[str, dict[str, int]] = {}
        try:
            entity_reg = er.async_get(self.hass)
            for reg_entry in entity_reg.entities.values():
                entry_id = getattr(reg_entry, "config_entry_id", None)
                if not entry_id:
                    continue
                c = conteggi.setdefault(
                    entry_id, {"totale": 0, "abilitate": 0, "disabilitate": 0}
                )
                c["totale"] += 1
                if reg_entry.disabled_by is not None:
                    c["disabilitate"] += 1
                else:
                    c["abilitate"] += 1
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Registry entita' non leggibile", exc_info=True)
        entries: list[dict[str, Any]] = []
        for entry in self.hass.config_entries.async_entries():
            if entry.domain == DOMAIN:
                continue
            c = conteggi.get(
                entry.entry_id,
                {"totale": 0, "abilitate": 0, "disabilitate": 0},
            )
            entries.append(
                {
                    "domain": entry.domain,
                    "title": entry.title,
                    "entry_id": entry.entry_id,
                    "state": getattr(entry.state, "name", str(entry.state)),
                    "source": entry.source,
                    "disabled": entry.disabled_by is not None,
                    "disabled_by": (
                        str(entry.disabled_by) if entry.disabled_by else None
                    ),
                    "entities_total": c["totale"],
                    "entities_enabled": c["abilitate"],
                    "entities_disabled": c["disabilitate"],
                }
            )
        return entries

    def _collect_update_entities(
        self, states: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Update entity Marketplace/add-on (platform dal registry)."""
        entity_reg = er.async_get(self.hass)
        voci: list[dict[str, Any]] = []
        for state in states:
            if not state["entity_id"].startswith("update."):
                continue
            if state.get("attributes", {}).get("restored"):
                continue
            reg_entry = entity_reg.async_get(state["entity_id"])
            attrs = state.get("attributes", {})
            voci.append(
                {
                    "entity_id": state["entity_id"],
                    "title": attrs.get("title")
                    or attrs.get("friendly_name")
                    or state["entity_id"],
                    "installed_version": attrs.get("installed_version"),
                    "release_url": attrs.get("release_url"),
                    "platform": reg_entry.platform if reg_entry else None,
                    "config_entry_id": (
                        reg_entry.config_entry_id if reg_entry else None
                    ),
                }
            )
        return voci

    async def _collect_dashboard_texts(self) -> list[str]:
        """Config dashboard Lovelace serializzate (best-effort).

        Legge le dashboard storage (e YAML se il frontend le espone
        gia' caricate); quelle non leggibili restano fuori e il
        controllo card dichiara il limite nel dettaglio.
        """
        testi: list[str] = []
        try:
            lovelace = self.hass.data.get("lovelace")
            dashboards = getattr(lovelace, "dashboards", None) or {}
            for dashboard in dashboards.values():
                try:
                    config = await dashboard.async_load(False)
                except Exception:  # noqa: BLE001
                    continue
                if config:
                    testi.append(json.dumps(config))
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Dashboard Lovelace non leggibili", exc_info=True)
        return testi

    async def _collect_dashboards(self) -> list[dict[str, Any]] | None:
        """Dashboard Lovelace leggibili [{nome, config}], None se ignote."""
        try:
            lovelace = self.hass.data.get("lovelace")
            dashboards = getattr(lovelace, "dashboards", None)
            if dashboards is None:
                return None
            voci: list[dict[str, Any]] = []
            for chiave, dashboard in dashboards.items():
                try:
                    config = await dashboard.async_load(False)
                except Exception:  # noqa: BLE001
                    continue
                if config:
                    nome = (getattr(dashboard, "config", None) or {}).get(
                        "title") or str(chiave)
                    voci.append({"nome": nome, "config": config})
            return voci
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Dashboard non leggibili", exc_info=True)
            return None

    # Chiavi config leggibili per il setup guidato: whitelist stretta,
    # mai password/token/segreti nelle diagnostiche.
    _SETUP_KEYS = {
        "notify_service", "notify_targets", "notify_enabled",
        "notify_start", "notify_finish", "notify_cold_alarm",
        "notify_utility_alarm", "maintenance_reminder_notify",
        "notify_group_enabled", "notify_group_services",
        "offline_alarm_enabled", "energy_price_eur_kwh",
        "entry_kind", "zones", "scadenza_tariffa_luce",
        "scadenza_tariffa_gas",
    }

    def _collect_setup_entries(self) -> list[dict[str, Any]]:
        """Config entry con sole chiavi note (data+options)."""
        voci = []
        for entry in self.hass.config_entries.async_entries():
            config = {
                k: v for k, v in {**entry.data, **entry.options}.items()
                if k in self._SETUP_KEYS
            }
            if "zones" in config and isinstance(config["zones"], list):
                config["zones"] = [
                    {k: z.get(k) for k in ("name", "nome", "flow_lpm")}
                    for z in config["zones"] if isinstance(z, dict)
                ]
            voci.append({
                "domain": entry.domain, "title": entry.title,
                "entry_id": entry.entry_id,
                "state": getattr(entry.state, "name", str(entry.state)),
                "source": entry.source,
                "disabled": entry.disabled_by is not None,
                "config": config,
            })
        return voci

    def _scan_frontend_versions_sync(
        self, resource_urls: list[str]
    ) -> list[dict[str, Any]]:
        """Versioni manifest/const/JS/resource delle custom integration.

        Legge solo custom_components/*/manifest.json, const.py
        (VERSION/FRONTEND_VERSION) e la prima riga dei JS frontend.
        """
        voci = []
        base = self.hass.config.path("custom_components")
        try:
            domini = sorted(os.listdir(base))
        except OSError:
            return voci
        for domain in domini:
            cartella = os.path.join(base, domain)
            manifest_path = os.path.join(cartella, "manifest.json")
            if not os.path.isfile(manifest_path):
                continue
            voce: dict[str, Any] = {"domain": domain}
            try:
                with open(manifest_path, encoding="utf-8") as fh:
                    manifest = json.load(fh)
                voce["nome"] = manifest.get("name") or domain
                voce["manifest"] = manifest.get("version")
            except (OSError, ValueError):
                continue
            const_path = os.path.join(cartella, "const.py")
            if os.path.isfile(const_path):
                try:
                    testo = open(const_path, encoding="utf-8").read()
                    m = re.search(
                        r'^(?:FRONTEND_VERSION|VERSION)\s*=\s*'
                        r'["\']([0-9][^"\']*)["\']', testo, re.M)
                    if m:
                        voce["const_version"] = m.group(1)
                except OSError:
                    pass
            frontend_dir = os.path.join(cartella, "frontend")
            if os.path.isdir(frontend_dir):
                for nome_file in sorted(os.listdir(frontend_dir)):
                    if not nome_file.endswith(".js"):
                        continue
                    try:
                        prima = open(os.path.join(
                            frontend_dir, nome_file),
                            encoding="utf-8").readline()
                    except OSError:
                        continue
                    m = re.search(r"\bv(\d+\.\d+\.\d+)\b", prima)
                    if m:
                        voce.setdefault("js_version", m.group(1))
                    for url in resource_urls:
                        if nome_file in url:
                            m = re.search(r"[?&]v=([0-9][^&]*)", url)
                            if m:
                                voce["resource_version"] = m.group(1)
            if len(voce) > 2:
                voci.append(voce)
        return voci

    async def _collect_frontend_versions(self) -> list[dict[str, Any]]:
        urls: list[str] = []
        try:
            lovelace = self.hass.data.get("lovelace")
            resources = getattr(lovelace, "resources", None)
            if resources is not None:
                await resources.async_load()
                urls = [str(r.get("url") or "")
                        for r in resources.async_items()]
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Resource Lovelace non leggibili",
                          exc_info=True)
        return await self.hass.async_add_executor_job(
            self._scan_frontend_versions_sync, urls)

    def _recorder_uses_mariadb(self) -> bool | None:
        """True/False se il recorder usa MariaDB/MySQL, None se ignoto."""
        try:
            instance = self.hass.data.get("recorder_instance")
            db_url = getattr(instance, "db_url", None)
            if not db_url:
                return None
            return "mysql" in str(db_url) or "mariadb" in str(db_url)
        except Exception:  # noqa: BLE001
            return None


    @staticmethod
    def _plain_backup_config(
        value: Any, depth: int = 0, _seen: set[int] | None = None
    ) -> Any:
        """Appiattisce la config backup in dict/list/primitivi.

        Le API interne del manager backup possono cambiare forma tra
        versioni: qui si estrae solo cio' che serve e si scartano
        sempre chiavi sensibili (password/chiave di cifratura): non
        devono mai finire in attributi o diagnostica.
        """
        if depth > 6 or value is None or isinstance(
            value, (bool, int, float, str)
        ):
            return value if depth <= 6 else None
        if isinstance(value, datetime.datetime):
            return value.isoformat()
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            value = dataclasses.asdict(value)
        _seen = _seen if _seen is not None else set()
        if id(value) in _seen:
            return None
        _seen = _seen | {id(value)}
        if isinstance(value, dict):
            plain: dict[str, Any] = {}
            for key, item in value.items():
                key_str = str(key)
                lowered = key_str.lower()
                if any(
                    parola in lowered
                    for parola in (
                        "password", "secret", "token",
                        "encryption_key", "private",
                    )
                ):
                    continue
                plain[key_str] = HomeDoctorCoordinator._plain_backup_config(
                    item, depth + 1, _seen
                )
            return plain
        if isinstance(value, (list, tuple, set)):
            return [
                HomeDoctorCoordinator._plain_backup_config(item, depth + 1, _seen)
                for item in value
            ]
        # Solo oggetti del componente backup: mai seguire riferimenti
        # generici (hass, store, ...) che porterebbero ovunque.
        if hasattr(value, "__dict__") and type(value).__module__.startswith(
            "homeassistant.components.backup"
        ):
            return HomeDoctorCoordinator._plain_backup_config(
                vars(value), depth + 1, _seen
            )
        return None

    @staticmethod
    def _find_backup_value(node: Any, keys: set[str]) -> list[Any]:
        """Valori di chiavi note in una config appiattita (ricorsivo)."""
        trovati: list[Any] = []
        if isinstance(node, dict):
            for key, item in node.items():
                if str(key).lower() in keys:
                    trovati.append(item)
                trovati.extend(
                    HomeDoctorCoordinator._find_backup_value(item, keys)
                )
        elif isinstance(node, list):
            for item in node:
                trovati.extend(
                    HomeDoctorCoordinator._find_backup_value(item, keys)
                )
        return trovati

    async def _async_collect_backup_info(
        self, states: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Stato backup da manager HA + sensori backup (difensivo).

        Ogni campo non rilevabile resta None: la logica in checks.py
        dichiara il limite invece di inventare dati. Da chiamare
        solo a HA completamente avviato.

        API reale del manager (HA 2025.1+): l'elenco si ottiene con
        ``await manager.async_get_backups()`` che restituisce
        ``(backups, agent_errors)``; le posizioni sono in
        ``manager.backup_agents`` e la configurazione in
        ``manager.config.data``. Non esistono attributi sincroni
        ``manager.backups``/``manager.agents``: cercarli rendeva il
        controllo sempre "non verificabile" anche con backup sani.
        Gli errori per singola posizione (es. Google Drive non
        raggiungibile) restano distinti dai problemi veri.
        """
        info: dict[str, Any] = {
            "disponibile": False,
            "backups": [],
            "agenti": [],
            "agenti_automatici": [],
            "agenti_in_errore": [],
            "retention": None,
            "ultimo_automatico_riuscito": None,
            "prossimo_automatico": None,
            "automatico_configurato": None,
            "evento_tipo": None,
            "motivo_fallimento": None,
            "protetti": None,
        }
        # Sensori/evento dell'integrazione backup integrata: utili
        # anche se il manager non fosse leggibile. L'entity_id
        # dell'evento e' localizzato (it: backup_automatico).
        for state in states:
            entity_id = state["entity_id"]
            valore = state.get("state")
            attrs = state.get("attributes", {})
            if entity_id.endswith("last_successful_automatic_backup"):
                if valore not in (None, "unknown", "unavailable"):
                    info["ultimo_automatico_riuscito"] = valore
            elif entity_id.endswith("next_scheduled_automatic_backup"):
                if valore not in (None, "unknown", "unavailable"):
                    info["prossimo_automatico"] = valore
            elif entity_id.startswith("event.") and (
                entity_id.endswith("automatic_backup")
                or entity_id.endswith("backup_automatico")
            ):
                info["evento_tipo"] = attrs.get("event_type")
                info["motivo_fallimento"] = attrs.get("failed_reason")
        if info["prossimo_automatico"]:
            info["automatico_configurato"] = True

        try:
            from homeassistant.components.backup import async_get_manager

            manager = async_get_manager(self.hass)
        except Exception:  # noqa: BLE001 - backup non disponibile
            _LOGGER.debug("Manager backup non leggibile", exc_info=True)
            return info

        agenti_noti: set[str] = set()
        protetti_visti: list[bool] = []

        # Posizioni note/configurate (backup_agents: dict id->agent).
        agents_raw = getattr(manager, "backup_agents", None)
        if agents_raw is None:
            agents_raw = getattr(manager, "agents", None)
        if isinstance(agents_raw, dict):
            agenti_noti.update(str(a) for a in agents_raw)
        elif isinstance(agents_raw, (list, tuple)):
            for agent in agents_raw:
                domain = getattr(agent, "domain", None)
                unique_id = getattr(agent, "unique_id", None)
                agent_id = getattr(agent, "agent_id", None) or getattr(
                    agent, "id", None
                ) or (
                    f"{domain}.{unique_id}" if domain and unique_id else None
                )
                if agent_id:
                    agenti_noti.add(str(agent_id))

        # Configurazione: retention, cifratura per posizione e
        # backup automatico configurato. Letta anche se l'elenco
        # copie fallisce: sono fatti distinti dal limite di verifica.
        config_raw = getattr(manager, "config", None)
        if config_raw is not None and hasattr(config_raw, "data"):
            config_raw = config_raw.data
        plain = self._plain_backup_config(config_raw)
        if isinstance(plain, dict):
            info["retention"] = estrai_retention(plain)
            agenti_cfg = plain.get("agents")
            if isinstance(agenti_cfg, dict):
                agenti_noti.update(str(a) for a in agenti_cfg)
            create_backup = plain.get("create_backup")
            if isinstance(create_backup, dict):
                for agent_id in create_backup.get("agent_ids") or []:
                    agenti_noti.add(str(agent_id))
                    info["agenti_automatici"].append(str(agent_id))
            for valore in self._find_backup_value(plain, {"protected"}):
                if isinstance(valore, bool):
                    protetti_visti.append(valore)
            if info["automatico_configurato"] is None:
                for valore in self._find_backup_value(
                    plain,
                    {"automatic_backups_configured",
                     "automatic_backup_enabled"},
                ):
                    if isinstance(valore, bool):
                        info["automatico_configurato"] = valore
                        break
            if not info["ultimo_automatico_riuscito"]:
                ultimo_cfg = plain.get("last_completed_automatic_backup")
                if ultimo_cfg:
                    info["ultimo_automatico_riuscito"] = ultimo_cfg
        info["agenti"] = sorted(agenti_noti)
        if protetti_visti:
            info["protetti"] = any(protetti_visti)

        # Elenco copie: async, con errori per singola posizione.
        backups_raw: Any = None
        agent_errors: Any = {}
        get_backups = getattr(manager, "async_get_backups", None)
        if callable(get_backups):
            try:
                result = await asyncio.wait_for(get_backups(), timeout=30)
            except Exception:  # noqa: BLE001 - limite di verifica
                _LOGGER.debug(
                    "Elenco backup non leggibile", exc_info=True
                )
                return info
            if isinstance(result, tuple) and len(result) == 2:
                backups_raw, agent_errors = result
            else:
                backups_raw = result
        else:
            # Forme vecchie/alternative del manager, se mai esistite.
            backups_raw = getattr(manager, "backups", None)
        if isinstance(backups_raw, dict):
            backups_raw = list(backups_raw.values())
        if not isinstance(backups_raw, (list, tuple)):
            return info
        info["disponibile"] = True
        if isinstance(agent_errors, dict):
            info["agenti_in_errore"] = sorted(
                str(a) for a in agent_errors
            )

        for backup in backups_raw:
            def campo(nome: str, _b: Any = backup) -> Any:
                if isinstance(_b, dict):
                    return _b.get(nome)
                return getattr(_b, nome, None)

            agents_copia = campo("agents") or {}
            if isinstance(agents_copia, dict):
                agent_ids = [str(a) for a in agents_copia]
                copie = list(agents_copia.values())
            elif isinstance(agents_copia, (list, tuple, set)):
                agent_ids = [str(a) for a in agents_copia]
                copie = []
            else:
                agent_ids, copie = [], []
            agenti_noti.update(agent_ids)
            protected = campo("protected")
            for copia in copie:
                copia_protected = (
                    copia.get("protected")
                    if isinstance(copia, dict)
                    else getattr(copia, "protected", None)
                )
                if isinstance(copia_protected, bool):
                    protetti_visti.append(copia_protected)
            if isinstance(protected, bool):
                protetti_visti.append(protected)
            info["backups"].append(
                {
                    "date": campo("date"),
                    "agents": agent_ids,
                    "protected": protected,
                }
            )
        info["agenti"] = sorted(agenti_noti)
        if protetti_visti:
            info["protetti"] = any(protetti_visti)
        return info

    async def _async_notify(self, title: str, message: str) -> bool:
        targets = self._option(CONF_NOTIFY_TARGETS, [])
        if not targets:
            return False
        await self.hass.services.async_call(
            "notify",
            "send_message",
            {"title": title, "message": message},
            target={"entity_id": targets},
            blocking=True,
        )
        return True

    async def async_send_weekly_report(self, problemi: list[dict]) -> bool:
        title, message = build_weekly_report(
            problemi, punteggio_salute(problemi)
        )
        return await self._async_notify(title, message)

    async def _maybe_weekly_report(
        self, problemi: list[dict], now: datetime.datetime
    ) -> None:
        if not self._option(CONF_WEEKLY_REPORT_ENABLED, False):
            return
        try:
            giorno = int(self._option(CONF_WEEKLY_REPORT_DAY, DEFAULT_WEEKLY_REPORT_DAY))
        except (TypeError, ValueError):
            giorno = 6
        ora_raw = str(
            self._option(CONF_WEEKLY_REPORT_TIME, DEFAULT_WEEKLY_REPORT_TIME)
        )
        try:
            parti = [int(x) for x in ora_raw.split(":")[:2]]
            ora, minuto = parti[0], parti[1] if len(parti) > 1 else 0
        except (ValueError, IndexError):
            ora, minuto = 10, 0
        locale = dt_util.as_local(now)
        if locale.weekday() != giorno:
            return
        if (locale.hour, locale.minute) < (ora, minuto):
            return
        settimana = f"{locale.isocalendar().year}-W{locale.isocalendar().week:02d}"
        if self._last_weekly_report == settimana:
            return
        if await self.async_send_weekly_report(problemi):
            self._last_weekly_report = settimana

    async def _async_update_data(self) -> dict[str, Any]:
        if not self._store_loaded:
            await self.async_load_store()
        now = dt_util.utcnow()
        states = self._collect_states()
        excluded = set(self._option(CONF_EXCLUDED_ENTITIES, []))
        battery_threshold = float(
            self._option(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD)
        )
        domain_hours = {
            dominio: float(self._option(chiave, 0) or 0)
            for chiave, dominio in DOMAIN_HOURS_OPTIONS.items()
        }

        problems, self._first_seen = detect_problems(
            states,
            now,
            unavailable_hours=float(
                self._option(CONF_UNAVAILABLE_HOURS, DEFAULT_UNAVAILABLE_HOURS)
            ),
            battery_threshold=battery_threshold,
            stale_automation_days=int(
                self._option(CONF_STALE_AUTOMATION_DAYS, DEFAULT_STALE_AUTOMATION_DAYS)
            ),
            excluded_entities=excluded,
            first_seen=self._first_seen,
            domain_hours=domain_hours,
        )

        # Aggiornamenti in attesa (usa/aggiorna first_seen).
        update_problems, self._first_seen = detect_pending_updates(
            states,
            now,
            update_days=float(self._option(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS)),
            first_seen=self._first_seen,
            excluded_entities=excluded,
        )
        problems += update_problems

        # Batterie in calo rapido (campiona e poi valuta).
        self._battery_history = update_battery_history(
            self._battery_history, states, now
        )
        problems += detect_battery_drain(
            states,
            self._battery_history,
            now,
            battery_threshold=battery_threshold,
            excluded_entities=excluded,
        )

        # Integrazioni in errore e morte/inutilizzate. Solo a HA
        # completamente avviato: durante lo startup molte entry sono
        # ancora not_loaded pur essendo in uso (falsi positivi al
        # riavvio); la scansione programmata a avvio completo li
        # ricontrolla con lo stato vero.
        config_entries = self._collect_config_entries()
        ha_avviato = self.hass.state is CoreState.running
        if ha_avviato:
            problems += detect_integration_errors(config_entries)
        if ha_avviato and self._option(
            CONF_UNUSED_INTEGRATIONS_ENABLED,
            DEFAULT_UNUSED_INTEGRATIONS_ENABLED,
        ):
            problems += detect_unused_integrations(config_entries)

        # Installato ma non usato (Marketplace/add-on/card): prudente,
        # solo duplicati evidenti e casi con mappa nota.
        if ha_avviato and self._option(
            CONF_MARKETPLACE_UNUSED_ENABLED,
            DEFAULT_MARKETPLACE_UNUSED_ENABLED,
        ):
            try:
                active_domains = {
                    e["domain"]
                    for e in config_entries
                    if not e.get("disabled")
                    and str(e.get("state") or "").lower() == "loaded"
                }
                problems += detect_marketplace_unused(
                    self._collect_update_entities(states),
                    active_domains,
                    await self._collect_dashboard_texts(),
                    recorder_uses_mariadb=self._recorder_uses_mariadb(),
                )
            except Exception:  # noqa: BLE001 - controllo opzionale
                _LOGGER.debug("Controllo Marketplace fallito", exc_info=True)

        # Riferimenti rotti nelle automazioni (best-effort: solo
        # automazioni in automations.yaml, package esclusi).
        try:
            automations = await self._collect_automations(states)
            problems += detect_broken_references(
                automations,
                self._known_entities(states),
                excluded_entities=excluded,
            )
        except Exception:  # noqa: BLE001 - controllo opzionale
            _LOGGER.debug("Controllo riferimenti fallito", exc_info=True)

        # Risorse di sistema (CPU/RAM/disco/temperatura): sensori
        # configurati o auto-rilevati da System Monitor. Nessun
        # sensore trovato = silenzio, solo nota informativa.
        risorse_sistema: dict[str, Any] = {
            "sensori": {}, "valori": {},
            "sensori_dettaglio": {}, "valori_dettaglio": {},
        }
        # Scheda Sistema: sensori risolti anche se gli avvisi risorse
        # sono disattivati; i problemi restano governati dall'opzione.
        try:
            configured_panel = {
                "cpu": self._option(CONF_SYSTEM_CPU_ENTITY, None),
                "ram": self._option(CONF_SYSTEM_RAM_ENTITY, None),
                "disk": self._option(CONF_SYSTEM_DISK_ENTITY, None),
                "temperature": self._option(
                    CONF_SYSTEM_TEMPERATURE_ENTITY, None
                ),
            }
            panel_sensors = resolve_system_sensors(states, configured_panel)
            detail_sensors = resolve_system_detail_sensors(states)
            per_id_panel = {st["entity_id"]: st for st in states}
            risorse_sistema = {
                "sensori": panel_sensors,
                "valori": {
                    k: per_id_panel[eid]["state"]
                    for k, eid in panel_sensors.items()
                    if eid in per_id_panel
                },
                "sensori_dettaglio": detail_sensors,
                "valori_dettaglio": {
                    k: per_id_panel[eid]["state"]
                    for k, eid in detail_sensors.items()
                    if eid in per_id_panel
                },
            }
        except Exception:  # noqa: BLE001 - scheda opzionale
            _LOGGER.debug("Risoluzione sensori Sistema fallita", exc_info=True)
        if self._option(
            CONF_SYSTEM_RESOURCES_ENABLED,
            DEFAULT_SYSTEM_RESOURCES_ENABLED,
        ):
            try:
                configured = {
                    "cpu": self._option(CONF_SYSTEM_CPU_ENTITY, None),
                    "ram": self._option(CONF_SYSTEM_RAM_ENTITY, None),
                    "disk": self._option(CONF_SYSTEM_DISK_ENTITY, None),
                    "temperature": self._option(
                        CONF_SYSTEM_TEMPERATURE_ENTITY, None
                    ),
                }
                self._system_sensors = resolve_system_sensors(
                    states, configured
                )
                resource_problems, self._resource_history = (
                    detect_system_resources(
                        states,
                        now,
                        sensors=self._system_sensors,
                        history=self._resource_history,
                        cpu_threshold=float(
                            self._option(
                                CONF_SYSTEM_CPU_THRESHOLD,
                                DEFAULT_SYSTEM_CPU_THRESHOLD,
                            )
                        ),
                        ram_threshold=float(
                            self._option(
                                CONF_SYSTEM_RAM_THRESHOLD,
                                DEFAULT_SYSTEM_RAM_THRESHOLD,
                            )
                        ),
                        disk_threshold=float(
                            self._option(
                                CONF_SYSTEM_DISK_THRESHOLD,
                                DEFAULT_SYSTEM_DISK_THRESHOLD,
                            )
                        ),
                        disk_critical=float(
                            self._option(
                                CONF_SYSTEM_DISK_CRITICAL,
                                DEFAULT_SYSTEM_DISK_CRITICAL,
                            )
                        ),
                        temperature_threshold=float(
                            self._option(
                                CONF_SYSTEM_TEMPERATURE_THRESHOLD,
                                DEFAULT_SYSTEM_TEMPERATURE_THRESHOLD,
                            )
                        ),
                        sustain_minutes=float(
                            self._option(
                                CONF_SYSTEM_SUSTAIN_MINUTES,
                                DEFAULT_SYSTEM_SUSTAIN_MINUTES,
                            )
                        ),
                        excluded_entities=excluded,
                    )
                )
                problems += resource_problems
                per_id = {st["entity_id"]: st for st in states}
                risorse_sistema["sensori"] = dict(self._system_sensors)
                risorse_sistema["valori"] = {
                    risorsa: per_id[eid]["state"]
                    for risorsa, eid in self._system_sensors.items()
                    if eid in per_id
                }
            except Exception:  # noqa: BLE001 - controllo opzionale
                _LOGGER.debug(
                    "Controllo risorse sistema fallito", exc_info=True
                )

        # Controllo backup: solo a HA avviato (manager pronto e
        # elenco completo, niente falsi "nessun backup" allo startup).
        backup_info: dict[str, Any] = {"controllo_attivo": False}
        if ha_avviato and self._option(
            CONF_BACKUP_ENABLED, DEFAULT_BACKUP_ENABLED
        ):
            try:
                raccolte = await self._async_collect_backup_info(states)
                problems += detect_backup_problems(
                    raccolte,
                    now,
                    max_age_days=float(
                        self._option(
                            CONF_BACKUP_MAX_AGE_DAYS,
                            DEFAULT_BACKUP_MAX_AGE_DAYS,
                        )
                    ),
                    offsite_required=bool(
                        self._option(
                            CONF_BACKUP_OFFSITE_REQUIRED,
                            DEFAULT_BACKUP_OFFSITE_REQUIRED,
                        )
                    ),
                    min_retention_copies=int(
                        self._option(
                            CONF_BACKUP_MIN_RETENTION_COPIES,
                            DEFAULT_BACKUP_MIN_RETENTION_COPIES,
                        )
                    ),
                    emergency_kit_confirmed=bool(
                        self._option(
                            CONF_BACKUP_EMERGENCY_KIT_CONFIRMED,
                            DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED,
                        )
                    ),
                )
                backup_info = {
                    "controllo_attivo": True,
                    **diagnostica_backup(raccolte, now),
                }
            except Exception:  # noqa: BLE001 - controllo opzionale
                _LOGGER.debug("Controllo backup fallito", exc_info=True)
                backup_info = {
                    "controllo_attivo": True,
                    "disponibile": False,
                    "limiti": "Controllo backup non riuscito in questa scansione.",
                }

        # Setup guidato + health check post-aggiornamento (solo a HA
        # avviato: allo startup entry/dashboard sono incomplete).
        setup_voci: list[dict[str, Any]] = []
        health_esito: dict[str, Any] = {
            "ok": True, "problemi": 0, "sezioni": {},
            "limiti": ["Controllo non eseguito in questa scansione."]}
        if ha_avviato and self._option(
            CONF_SETUP_CHECK_ENABLED, DEFAULT_SETUP_CHECK_ENABLED
        ):
            try:
                setup_voci = setup_checklist(
                    self._collect_setup_entries(), now,
                    backup=(backup_info if backup_info.get(
                        "controllo_attivo") else None),
                    backup_controllo_attivo=bool(self._option(
                        CONF_BACKUP_ENABLED, DEFAULT_BACKUP_ENABLED)),
                )
                problems += setup_problems(setup_voci)
            except Exception:  # noqa: BLE001 - controllo opzionale
                _LOGGER.debug("Setup guidato fallito", exc_info=True)
        if ha_avviato and self._option(
            CONF_HEALTH_CHECK_ENABLED, DEFAULT_HEALTH_CHECK_ENABLED
        ):
            try:
                health_esito = health_check(
                    states, config_entries,
                    known_entities=self._known_entities(states),
                    dashboards=await self._collect_dashboards(),
                    frontend=await self._collect_frontend_versions(),
                    excluded_entities=excluded,
                )
                problems += health_problems(health_esito)
            except Exception:  # noqa: BLE001 - controllo opzionale
                _LOGGER.debug("Health check fallito", exc_info=True)

        problems = sort_problems(problems)
        # Diagnostica guidata: contesto dal registry (dispositivo e
        # integrazione dell'entita') per aprire le pagine giuste.
        contesto_entita = {
            st["entity_id"]: {
                "device_id": st.get("device_id"),
                "config_entry_id": st.get("config_entry_id"),
                "integration_domain": (
                    st.get("platform") if st.get("config_entry_id") else None
                ),
            }
            for st in states
        }
        problems = arricchisci_problemi(problems, contesto_entita)
        problems, ignorati, self._ignored = filter_ignored(
            problems, self._ignored, now
        )

        punteggio = punteggio_salute(problems)
        self._score_history = aggiorna_storico_punteggio(
            self._score_history, punteggio, now
        )

        # Baseline persistente: notifica solo problemi davvero nuovi
        # rispetto alla baseline salvata. Solo su scansioni a HA
        # avviato: durante lo startup l'elenco e' incompleto e
        # aggiornare la baseline farebbe rinotificare al riavvio
        # problemi gia' noti (o inizializzarla su dati parziali).
        if ha_avviato:
            nuovi, nuova_baseline, prima_scansione = valuta_baseline(
                problems,
                self._baseline if self._baseline_inizializzata else None,
            )
            if prima_scansione:
                # Prima scansione in assoluto: baseline senza spam.
                self._baseline = nuova_baseline
                self._baseline_inizializzata = True
            elif nuovi and self._option(CONF_NOTIFY_ENABLED, False):
                title, message = build_notification(nuovi)
                try:
                    inviata = await self._async_notify(title, message)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Notifica nuovi problemi fallita")
                    inviata = False
                # Se l'invio fallisce, i nuovi restano fuori dalla
                # baseline e vengono riprovati alla prossima
                # scansione; i risolti escono comunque.
                self._baseline = (
                    nuova_baseline
                    if inviata
                    else nuova_baseline - {p["key"] for p in nuovi}
                )
            else:
                # Nessun nuovo, oppure notifiche spente: i problemi
                # presenti diventano noti (niente spam se le
                # notifiche vengono attivate in seguito).
                self._baseline = nuova_baseline
            self._notified = set(self._baseline)

        await self._maybe_weekly_report(problems, now)
        await self._async_save_store()

        per_tipo: dict[str, int] = {}
        per_gravita: dict[str, int] = {}
        for p in problems:
            per_tipo[p["tipo"]] = per_tipo.get(p["tipo"], 0) + 1
            per_gravita[p["gravita"]] = per_gravita.get(p["gravita"], 0) + 1
        return {
            "problemi": problems,
            "problemi_ignorati": ignorati,
            "conteggi_tipo": per_tipo,
            "conteggi_gravita": per_gravita,
            "ultimo_controllo": now.isoformat(),
            "punteggio_salute": punteggio,
            "storico_punteggio": self._score_history,
            "risorse_sistema": risorse_sistema,
            "backup": backup_info,
            "setup_checklist": setup_voci,
            "health_check": health_esito,
            "baseline_problemi": sorted(self._baseline),
        }
