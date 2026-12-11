"""Test standalone della logica di rilevamento (senza Home Assistant)."""

import datetime
import importlib.util
import pathlib
import sys

spec = importlib.util.spec_from_file_location(
    "checks",
    pathlib.Path(__file__).parent.parent
    / "custom_components/home_doctor/checks.py",
)
checks = importlib.util.module_from_spec(spec)
sys.modules["checks"] = checks
spec.loader.exec_module(checks)

NOW = datetime.datetime(2026, 12, 11, 12, 0, tzinfo=datetime.timezone.utc)


def state(entity_id, value, attrs=None, days_ago=None, **extra):
    s = {"entity_id": entity_id, "state": value, "attributes": attrs or {}}
    if days_ago is not None:
        s["last_changed"] = NOW - datetime.timedelta(days=days_ago)
    s.update(extra)
    return s


def main():
    states = [
        # luce offline da 8 giorni -> unavailable alta
        state("light.piantana", "unavailable",
              {"friendly_name": "Piantana"}, days_ago=8),
        # due entita' stesso dispositivo offline -> un problema raggruppato
        state("light.vialetto", "unavailable", {"friendly_name": "Vialetto"},
              days_ago=8, device_id="dev1", device_name="Shelly vialetto"),
        state("sensor.vialetto_power", "unavailable",
              {"friendly_name": "Vialetto potenza"}, days_ago=8,
              device_id="dev1", device_name="Shelly vialetto"),
        # unavailable recente -> nessun problema
        state("switch.tv", "unavailable", {}, days_ago=0),
        # unknown da 3 giorni -> problema
        state("sensor.octopus_flex", "unknown", {}, days_ago=3),
        # fantasma
        state("automation.vecchia", "unavailable", {"restored": True}),
        # batteria scarica critica e media
        state("sensor.blink_cucina_battery", "5",
              {"device_class": "battery", "friendly_name": "Blink Cucina"}),
        state("sensor.telecomando_battery", "15", {"device_class": "battery"}),
        state("sensor.ok_battery", "80", {"device_class": "battery"}),
        # automazioni: unavailable, mai scattata vecchia, mai scattata
        # recente, ferma da 200 giorni, sana
        state("automation.rotta", "unavailable", {"friendly_name": "Rotta"}),
        state("automation.mai", "on", {"last_triggered": None},
              created_at=NOW - datetime.timedelta(days=300)),
        state("automation.nuova", "on", {"last_triggered": None},
              created_at=NOW - datetime.timedelta(days=2)),
        state("automation.ferma", "on",
              {"last_triggered": (NOW - datetime.timedelta(days=200)).isoformat()}),
        state("automation.sana", "on",
              {"last_triggered": (NOW - datetime.timedelta(days=1)).isoformat()}),
        # entita' sana
        state("light.salotto", "on", {}),
        # esclusa esplicitamente
        state("light.esclusa", "unavailable", {}, days_ago=30),
    ]
    problems, first_seen = checks.detect_problems(
        states, NOW, excluded_entities={"light.esclusa"}
    )
    keys = {p["key"] for p in problems}
    attese = {
        "unavailable:light.piantana",
        "unavailable_device:dev1",
        "unknown:sensor.octopus_flex",
        "ghost:automation.vecchia",
        "battery:sensor.blink_cucina_battery",
        "battery:sensor.telecomando_battery",
        "automation_unavailable:automation.rotta",
        "automation_never:automation.mai",
        "automation_stale:automation.ferma",
    }
    assert keys == attese, f"chiavi inattese: {keys ^ attese}"

    per_key = {p["key"]: p for p in problems}
    assert per_key["unavailable:light.piantana"]["gravita"] == "alta"
    assert per_key["battery:sensor.blink_cucina_battery"]["gravita"] == "alta"
    assert per_key["battery:sensor.telecomando_battery"]["gravita"] == "media"
    assert "2 entità" in per_key["unavailable_device:dev1"]["dettaglio"]
    # ordinamento: prima le gravita' alte
    assert problems[0]["gravita"] == "alta"

    # first_seen: la TV appena offline e' tracciata ma non segnalata;
    # dopo 25 ore con lo stesso first_seen diventa problema.
    assert "unavailable:switch.tv" in first_seen
    problems2, _ = checks.detect_problems(
        states, NOW + datetime.timedelta(hours=25),
        excluded_entities={"light.esclusa"}, first_seen=first_seen,
    )
    assert "unavailable:switch.tv" in {p["key"] for p in problems2}

    # entita' tornata normale: first_seen ripulita
    states_ok = [state("light.piantana", "on", {})]
    _, first_seen3 = checks.detect_problems(
        states_ok, NOW, first_seen=first_seen
    )
    assert "unavailable:light.piantana" not in first_seen3

    # soglia automazioni ferme disattivata
    problems4, _ = checks.detect_problems(
        states, NOW, stale_automation_days=0,
        excluded_entities={"light.esclusa"},
    )
    tipi4 = {p["tipo"] for p in problems4}
    assert "automation_never_run" not in tipi4
    assert "automation_stale" not in tipi4

    print(f"OK: {len(problems)} problemi rilevati come atteso")
    for p in problems:
        print(f" - [{p['gravita']}] {p['tipo']}: {p['nome']} — {p['dettaglio']}")


if __name__ == "__main__":
    main()
