"""Costanti dell'integrazione Home Doctor."""

DOMAIN = "home_doctor"

CONF_UNAVAILABLE_HOURS = "unavailable_hours"
CONF_BATTERY_THRESHOLD = "battery_threshold"
CONF_STALE_AUTOMATION_DAYS = "stale_automation_days"
CONF_EXCLUDED_ENTITIES = "excluded_entities"
CONF_NOTIFY_ENABLED = "notify_enabled"
CONF_NOTIFY_TARGETS = "notify_targets"
CONF_UPDATE_DAYS = "update_days"
CONF_UNUSED_INTEGRATIONS_ENABLED = "unused_integrations_enabled"
CONF_MARKETPLACE_UNUSED_ENABLED = "marketplace_unused_enabled"
CONF_WEEKLY_REPORT_ENABLED = "weekly_report_enabled"
CONF_WEEKLY_REPORT_DAY = "weekly_report_day"
CONF_WEEKLY_REPORT_TIME = "weekly_report_time"
CONF_SYSTEM_RESOURCES_ENABLED = "system_resources_enabled"
CONF_SYSTEM_CPU_ENTITY = "system_cpu_entity"
CONF_SYSTEM_RAM_ENTITY = "system_ram_entity"
CONF_SYSTEM_DISK_ENTITY = "system_disk_entity"
CONF_SYSTEM_TEMPERATURE_ENTITY = "system_temperature_entity"
CONF_SYSTEM_CPU_THRESHOLD = "system_cpu_threshold"
CONF_SYSTEM_RAM_THRESHOLD = "system_ram_threshold"
CONF_SYSTEM_DISK_THRESHOLD = "system_disk_threshold"
CONF_SYSTEM_DISK_CRITICAL = "system_disk_critical"
CONF_SYSTEM_TEMPERATURE_THRESHOLD = "system_temperature_threshold"
CONF_SYSTEM_SUSTAIN_MINUTES = "system_sustain_minutes"
CONF_BACKUP_ENABLED = "backup_enabled"
CONF_BACKUP_MAX_AGE_DAYS = "backup_max_age_days"
CONF_BACKUP_OFFSITE_REQUIRED = "backup_offsite_required"
CONF_BACKUP_MIN_RETENTION_COPIES = "backup_min_retention_copies"
CONF_BACKUP_EMERGENCY_KIT_CONFIRMED = "backup_emergency_kit_confirmed"
CONF_SETUP_CHECK_ENABLED = "setup_check_enabled"
CONF_HEALTH_CHECK_ENABLED = "health_check_enabled"
# Soglie unavailable per dominio: chiave opzione -> dominio HA.
DOMAIN_HOURS_OPTIONS = {
    "unavailable_hours_light": "light",
    "unavailable_hours_switch": "switch",
    "unavailable_hours_sensor": "sensor",
    "unavailable_hours_binary_sensor": "binary_sensor",
    "unavailable_hours_media_player": "media_player",
    "unavailable_hours_climate": "climate",
    "unavailable_hours_cover": "cover",
    "unavailable_hours_lock": "lock",
    "unavailable_hours_camera": "camera",
}

DEFAULT_UNAVAILABLE_HOURS = 24
DEFAULT_BATTERY_THRESHOLD = 20
DEFAULT_STALE_AUTOMATION_DAYS = 90
DEFAULT_REFRESH_MINUTES = 30
DEFAULT_UPDATE_DAYS = 14
DEFAULT_UNUSED_INTEGRATIONS_ENABLED = True
DEFAULT_MARKETPLACE_UNUSED_ENABLED = True
DEFAULT_WEEKLY_REPORT_DAY = "6"  # domenica (0=lunedi')
DEFAULT_WEEKLY_REPORT_TIME = "10:00:00"
DEFAULT_SYSTEM_RESOURCES_ENABLED = True
DEFAULT_SYSTEM_CPU_THRESHOLD = 90
DEFAULT_SYSTEM_RAM_THRESHOLD = 90
DEFAULT_SYSTEM_DISK_THRESHOLD = 85
DEFAULT_SYSTEM_DISK_CRITICAL = 95
DEFAULT_SYSTEM_TEMPERATURE_THRESHOLD = 80
DEFAULT_SYSTEM_SUSTAIN_MINUTES = 10
DEFAULT_BACKUP_ENABLED = True
DEFAULT_BACKUP_MAX_AGE_DAYS = 3
DEFAULT_BACKUP_OFFSITE_REQUIRED = True
# 0 = retention solo riportata in diagnostica, nessun problema.
DEFAULT_BACKUP_MIN_RETENTION_COPIES = 0
# HA non espone se l'emergency kit e' stato scaricato: lo conferma
# l'utente nelle opzioni. Nessun default personale.
DEFAULT_BACKUP_EMERGENCY_KIT_CONFIRMED = False
DEFAULT_SETUP_CHECK_ENABLED = True
DEFAULT_HEALTH_CHECK_ENABLED = True

PANEL_URL_PATH = "home-doctor"
PANEL_TITLE = "Home Doctor"
PANEL_ICON = "mdi:stethoscope"
FRONTEND_URL = "/home_doctor"
CARD_URL = "/home_doctor/home-doctor-card.js"
PANEL_URL = "/home_doctor/home-doctor-panel.js"
FRONTEND_VERSION = "0.10.3"
# Tag versionato: bypassa la classe vecchia gia' registrata nella sessione frontend.
PANEL_ELEMENT = f"home-doctor-panel-{FRONTEND_VERSION.replace('.', '-')}"

NOTIFY_TITLE = "🩺 Home Doctor"

TIPO_LABELS = {
    "unavailable": "Entità non raggiungibili",
    "unknown": "Sensori in stato sconosciuto",
    "ghost": "Entità fantasma",
    "battery_low": "Batterie scariche",
    "automation_unavailable": "Automazioni non disponibili",
    "automation_never_run": "Automazioni mai scattate",
    "automation_stale": "Automazioni ferme da tempo",
    "broken_reference": "Riferimenti rotti nelle automazioni",
    "integration_error": "Integrazioni in errore",
    "update_pending": "Aggiornamenti in attesa",
    "battery_draining": "Batterie in calo rapido",
    "integration_unused": "Integrazioni morte o inutilizzate",
    "marketplace_unused": "Installato ma non usato (Marketplace)",
    "system_resource": "Risorse di sistema",
    "backup": "Backup",
    "setup_incompleto": "Configurazione incompleta (setup guidato)",
    "health_check": "Health check post-aggiornamento",
}


def build_notification(problemi: list[dict]) -> tuple[str, str]:
    """Titolo e messaggio per i nuovi problemi rilevati."""
    if len(problemi) == 1:
        p = problemi[0]
        return NOTIFY_TITLE, f"Nuovo problema: {p['nome']} — {p['dettaglio']}"
    righe = [f"{len(problemi)} nuovi problemi rilevati:"]
    for p in problemi[:5]:
        righe.append(f"• {p['nome']}: {p['dettaglio']}")
    if len(problemi) > 5:
        righe.append(f"…e altri {len(problemi) - 5}. Apri il pannello Home Doctor.")
    return NOTIFY_TITLE, "\n".join(righe)


def build_weekly_report(problemi: list[dict], punteggio: int) -> tuple[str, str]:
    """Titolo e messaggio del report settimanale."""
    if not problemi:
        return NOTIFY_TITLE, (
            f"Report settimanale: punteggio salute {punteggio}/100, "
            "nessun problema rilevato 🎉"
        )
    conteggi: dict[str, int] = {}
    for p in problemi:
        conteggi[p["gravita"]] = conteggi.get(p["gravita"], 0) + 1
    parti = [f"{len(problemi)} problemi"]
    if conteggi.get("alta"):
        parti.append(f"{conteggi['alta']} urgenti")
    if conteggi.get("media"):
        parti.append(f"{conteggi['media']} da guardare")
    if conteggi.get("bassa"):
        parti.append(f"{conteggi['bassa']} lievi")
    righe = [
        f"Report settimanale: punteggio salute {punteggio}/100, "
        + ", ".join(parti) + "."
    ]
    for p in problemi[:5]:
        righe.append(f"• {p['nome']}: {p['dettaglio']}")
    if len(problemi) > 5:
        righe.append(f"…e altri {len(problemi) - 5}. Apri il pannello Home Doctor.")
    return NOTIFY_TITLE, "\n".join(righe)
