"""Costanti dell'integrazione Home Doctor."""

DOMAIN = "home_doctor"

CONF_UNAVAILABLE_HOURS = "unavailable_hours"
CONF_BATTERY_THRESHOLD = "battery_threshold"
CONF_STALE_AUTOMATION_DAYS = "stale_automation_days"
CONF_EXCLUDED_ENTITIES = "excluded_entities"
CONF_NOTIFY_ENABLED = "notify_enabled"
CONF_NOTIFY_TARGETS = "notify_targets"

DEFAULT_UNAVAILABLE_HOURS = 24
DEFAULT_BATTERY_THRESHOLD = 20
DEFAULT_STALE_AUTOMATION_DAYS = 90
DEFAULT_REFRESH_MINUTES = 30

PANEL_URL_PATH = "home-doctor"
PANEL_TITLE = "Home Doctor"
PANEL_ICON = "mdi:stethoscope"
PANEL_ELEMENT = "home-doctor-panel"
FRONTEND_URL = "/home_doctor"
CARD_URL = "/home_doctor/home-doctor-card.js"
PANEL_URL = "/home_doctor/home-doctor-panel.js"
FRONTEND_VERSION = "0.2.0"

NOTIFY_TITLE = "🩺 Home Doctor"

TIPO_LABELS = {
    "unavailable": "Entità non raggiungibili",
    "unknown": "Sensori in stato sconosciuto",
    "ghost": "Entità fantasma",
    "battery_low": "Batterie scariche",
    "automation_unavailable": "Automazioni non disponibili",
    "automation_never_run": "Automazioni mai scattate",
    "automation_stale": "Automazioni ferme da tempo",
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
