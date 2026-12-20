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
        # fantasma singolo
        state("automation.vecchia", "unavailable", {"restored": True}),
        # fantasmi stesso dispositivo -> un problema raggruppato
        state("sensor.echo_allarme", "unavailable",
              {"restored": True, "friendly_name": "Echo Dot Prossimo allarme"},
              device_id="dev2", device_name="Echo Dot"),
        state("sensor.echo_timer", "unavailable",
              {"restored": True, "friendly_name": "Echo Dot Prossimo timer"},
              device_id="dev2", device_name="Echo Dot"),
        # fantasmi senza dispositivo, stesso prefisso nome -> raggruppati
        state("switch.patio_ingresso", "unavailable",
              {"restored": True, "friendly_name": "Luci Patio Ingresso"}),
        state("switch.patio_riavvia", "unavailable",
              {"restored": True, "friendly_name": "Luci Patio Riavvia"}),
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
        "ghost_device:dev2",
        "ghost_prefix:luci patio",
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
    assert per_key["unavailable_device:dev1"]["entita"] == [
        "light.vialetto", "sensor.vialetto_power"]
    # ghost raggruppati: nome dispositivo/prefisso + elenco entita'
    assert per_key["ghost_device:dev2"]["nome"] == "Echo Dot"
    assert len(per_key["ghost_device:dev2"]["entita"]) == 2
    assert per_key["ghost_prefix:luci patio"]["nome"] == "Luci Patio"
    assert len(per_key["ghost_prefix:luci patio"]["entita"]) == 2
    # first_seen seminato da last_changed: offline da 8 giorni segnalata
    # subito, anche senza first_seen precedente
    assert first_seen["unavailable:light.piantana"] == (
        NOW - datetime.timedelta(days=8)).isoformat()
    # first_seen recente ma last_changed vecchio: vince il piu' vecchio
    _, fs_seed = checks.detect_problems(
        states, NOW, excluded_entities={"light.esclusa"},
        first_seen={"unavailable:light.piantana": NOW.isoformat()})
    assert fs_seed["unavailable:light.piantana"] == (
        NOW - datetime.timedelta(days=8)).isoformat()
    # punteggio salute: tetti per fascia
    assert checks.punteggio_salute([]) == 100
    assert checks.punteggio_salute(
        [{"gravita": "bassa"}] * 84) == 84
    assert checks.punteggio_salute(
        [{"gravita": "alta"}] * 2 + [{"gravita": "media"}]) == 76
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

    # --- soglie per dominio: luce segnalata dopo 2h, TV dopo 72h ---
    stati_dominio = [
        state("light.cucina", "unavailable", {},
              last_changed=NOW - datetime.timedelta(hours=3)),
        state("media_player.tv", "unavailable", {},
              last_changed=NOW - datetime.timedelta(hours=30)),
    ]
    probs_dom, _ = checks.detect_problems(
        stati_dominio, NOW,
        domain_hours={"light": 2, "media_player": 72},
    )
    assert {p["key"] for p in probs_dom} == {"unavailable:light.cucina"}

    # --- riferimenti rotti ---
    automazioni = [
        {"entity_id": "automation.albero", "nome": "Albero",
         "automation_id": "111",
         "config": {"trigger": [{"platform": "sun", "event": "sunset"}],
                    "action": [{"service": "switch.turn_on",
                                "target": {"entity_id": "switch.albero"}},
                               {"service": "notify.mobile_app_TUO_TELEFONO",
                                "data": {"message": "ciao"}}]}},
        {"entity_id": "automation.sana", "nome": "Sana",
         "automation_id": "222",
         "config": {"trigger": [{"platform": "state",
                                 "entity_id": "light.salotto"}],
                    "condition": [{"condition": "template",
                                   "value_template":
                                   "{{ states('sensor.temperatura')|float > 20 }}"}],
                    "action": [{"service": "light.turn_on",
                                "target": {"entity_id": ["light.salotto"]}}]}},
    ]
    note = {"light.salotto", "sensor.temperatura", "automation.albero",
            "automation.sana"}
    rotti = checks.detect_broken_references(automazioni, note)
    assert len(rotti) == 1 and rotti[0]["entity_id"] == "automation.albero"
    assert "switch.albero" in rotti[0]["dettaglio"]
    assert "TUO_TELEFONO" in rotti[0]["dettaglio"]
    assert rotti[0]["gravita"] == "alta"
    assert rotti[0]["automation_id"] == "111"

    # Casi reali v0.3.0: variabili template, attributi, pacchetti e ID
    # device non sono entity_id; light.garage resta un vero positivo.
    automazioni_reali = [
        {"entity_id": "automation.meteo_giornaliero_famiglia",
         "nome": "Promemoria - Meteo del giorno ☀️ (famiglia)",
         "automation_id": "333",
         "config": {
             "variables": {"sensor": {"temperature": 21}},
             "trigger": [{"platform": "state",
                          "entity_id": "weather.meteo_home"}],
             "condition": [{
                 "condition": "device",
                 "device_id": "0123456789abcdef0123456789abcdef",
                 "entity_id": "0123456789abcdef0123456789abcdef",
             }, {
                 "condition": "device",
                 "entity_id": "123e4567-e89b-12d3-a456-426614174000",
             }],
             "action": [
                 {"service": "weather.get_forecasts",
                  "target": {"entity_id": "weather.meteo_home"},
                  "data": {"type": "daily"},
                  "response_variable": "today"},
                 {"service": "notify.mobile_app_telefono_luca",
                  "data": {"message": (
                      "{{ today.condition }} {{ today.temperature }} "
                      "{{ trigger.to_state.state }} {{ trigger.entity_id }} "
                      "{{ this.entity_id }} {{ repeat.index }} "
                      "{{ namespace(found=false).found }} "
                      "{{ sensor.temperature }} {{ data.action }} "
                      "{{ item.summary }} com.fracarro"
                  )}},
             ]}},
        {"entity_id": "automation.garage", "nome": "Garage",
         "automation_id": "444",
         "config": {"action": [
             {"service": "light.turn_on",
              "target": {"entity_id": "light.garage"}},
             {"service": "notify.mobile_app_TUO_TELEFONO",
              "data": {"message": "ciao"}},
         ]}},
    ]
    note_reali = {
        "weather.meteo_home", "automation.meteo_giornaliero_famiglia",
        "automation.garage",
    }
    rotti_reali = checks.detect_broken_references(
        automazioni_reali, note_reali
    )
    assert len(rotti_reali) == 1
    assert rotti_reali[0]["entity_id"] == "automation.garage"
    assert "light.garage" in rotti_reali[0]["dettaglio"]
    assert "TUO_TELEFONO" in rotti_reali[0]["dettaglio"]
    for falso_positivo in (
        "today.condition", "today.temperature", "trigger.to_state",
        "trigger.entity_id", "data.action", "item.summary", "com.fracarro",
        "0123456789abcdef0123456789abcdef",
        "123e4567-e89b-12d3-a456-426614174000",
    ):
        assert falso_positivo not in rotti_reali[0]["dettaglio"]

    # notify.* come servizio/gruppo legacy e citato in descrizione non
    # e' un'entita' rotta; come target entity_id invece va verificato.
    automazioni_notify = [
        {"entity_id": "automation.allarme_notifiche", "nome": "Allarme",
         "automation_id": "555",
         "config": {
             "alias": "Allarme - Notifiche attivo/disattivo",
             "description": "Notifica alla famiglia (notify.famiglia).",
             "actions": [{"action": "notify.famiglia",
                          "data": {"message": "via notify.famiglia"}}],
         }},
        {"entity_id": "automation.notify_rotta", "nome": "Notify rotta",
         "automation_id": "666",
         "config": {"actions": [
             {"action": "notify.send_message",
              "target": {"entity_id": "notify.telefono_mancante"}},
         ]}},
    ]
    rotti_notify = checks.detect_broken_references(
        automazioni_notify,
        {"automation.allarme_notifiche", "automation.notify_rotta"},
    )
    assert len(rotti_notify) == 1
    assert rotti_notify[0]["entity_id"] == "automation.notify_rotta"
    assert "notify.telefono_mancante" in rotti_notify[0]["dettaglio"]

    # Casi reali 19/12/2026: pattern regex in selectattr match e tipo
    # di device trigger non sono riferimenti rotti; l'entita' vera del
    # trigger sta in target.entity_id e va comunque verificata.
    automazioni_pattern = [
        {"entity_id": "automation.allarme_guasti", "nome": "Guasti",
         "automation_id": "777",
         "config": {"actions": [{"action": "notify.famiglia", "data": {
             "message": ("{{ states.binary_sensor | selectattr("
                         "'entity_id','match',"
                         "'binary_sensor.allarme_.*') | list }}")}}]}},
        {"entity_id": "automation.citofono", "nome": "Citofono",
         "automation_id": "888",
         "config": {"triggers": [{
             "id": "event.citofono_posto_esterno",
             "trigger": "event.received",
             "target": {"entity_id": "event.citofono_posto_esterno"},
             "options": {"event_type": ["ring"]}}]}},
        {"entity_id": "automation.citofono_rotto", "nome": "Citofono rotto",
         "automation_id": "999",
         "config": {"triggers": [{
             "trigger": "event.received",
             "target": {"entity_id": "event.citofono_mancante"}}]}},
    ]
    rotti_pattern = checks.detect_broken_references(
        automazioni_pattern,
        {"automation.allarme_guasti", "automation.citofono",
         "automation.citofono_rotto", "event.citofono_posto_esterno"},
    )
    assert len(rotti_pattern) == 1
    assert rotti_pattern[0]["entity_id"] == "automation.citofono_rotto"
    assert "event.citofono_mancante" in rotti_pattern[0]["dettaglio"]
    assert "event.received" not in rotti_pattern[0]["dettaglio"]

    # --- integrazioni in errore ---
    errori = checks.detect_integration_errors([
        {"domain": "tuya", "title": "Tuya", "entry_id": "a",
         "state": "SETUP_ERROR", "disabled": False},
        {"domain": "blink", "title": "Blink", "entry_id": "b",
         "state": "setup_retry", "disabled": False},
        {"domain": "hue", "title": "Hue", "entry_id": "c",
         "state": "loaded", "disabled": False},
        {"domain": "vecchia", "title": "Vecchia", "entry_id": "d",
         "state": "setup_error", "disabled": True},
    ])
    assert len(errori) == 2
    assert errori[0]["gravita"] == "alta" and errori[1]["gravita"] == "media"

    # --- aggiornamenti in attesa ---
    stati_update = [
        state("update.core", "on", {"latest_version": "2026.12.2"},
              days_ago=20),
        state("update.recente", "on", {}, days_ago=2),
        state("update.ok", "off", {}, days_ago=60),
    ]
    upd, fs_upd = checks.detect_pending_updates(stati_update, NOW, update_days=14)
    assert [p["key"] for p in upd] == ["update:update.core"]
    assert "2026.12.2" in upd[0]["dettaglio"]
    assert "update:update.recente" in fs_upd  # tracciato, non segnalato
    upd_off, fs_off = checks.detect_pending_updates(
        stati_update, NOW, update_days=0, first_seen=fs_upd)
    assert upd_off == [] and not any(k.startswith("update:") for k in fs_off)

    # --- batterie in calo rapido ---
    storico = {
        # 90 -> 55 in 14 giorni: -2.5/giorno, restano ~22 giorni
        "sensor.serratura_battery": [["2026-11-27", 90], ["2026-12-11", 55]],
        # calo lento: restano mesi
        "sensor.lento_battery": [["2026-11-27", 95], ["2026-12-11", 90]],
        # gia' sotto soglia: non duplicare
        "sensor.scarica_battery": [["2026-11-27", 60], ["2026-12-11", 15]],
        # ricaricata
        "sensor.ricaricata_battery": [["2026-11-27", 40], ["2026-12-11", 100]],
        # storico troppo corto
        "sensor.nuova_battery": [["2026-12-09", 90], ["2026-12-11", 60]],
    }
    stati_batt = [
        state(eid, str(c[-1][1]), {"device_class": "battery"})
        for eid, c in storico.items()
    ]
    calo = checks.detect_battery_drain(stati_batt, storico, NOW)
    assert [p["key"] for p in calo] == ["battery_draining:sensor.serratura_battery"]
    # campionamento: max 1/giorno, potatura oltre 30 giorni
    hist2 = checks.update_battery_history(
        {"sensor.x_battery": [["2026-10-01", 99], ["2026-12-11", 50]]},
        [state("sensor.x_battery", "48", {"device_class": "battery"})],
        NOW,
    )
    assert hist2["sensor.x_battery"] == [["2026-12-11", 48.0]]

    # --- ignorati/posticipati ---
    base = [
        {"key": "a", "tipo": "ghost", "nome": "A", "gravita": "bassa"},
        {"key": "b", "tipo": "ghost", "nome": "B", "gravita": "bassa"},
        {"key": "c", "tipo": "ghost", "nome": "C", "gravita": "bassa"},
    ]
    attivi, ignorati, rimasti = checks.filter_ignored(
        base,
        {"a": (NOW + datetime.timedelta(days=30)).isoformat(),
         "b": None,
         "c": (NOW - datetime.timedelta(days=1)).isoformat()},
        NOW,
    )
    assert [p["key"] for p in attivi] == ["c"]  # posticipazione scaduta
    assert {p["key"] for p in ignorati} == {"a", "b"}
    assert "c" not in rimasti and rimasti["b"] is None

    # --- storico punteggio ---
    storia = checks.aggiorna_storico_punteggio(
        [{"data": "2026-08-01", "punteggio": 50},
         {"data": "2026-12-10", "punteggio": 80}],
        76, NOW,
    )
    assert storia == [{"data": "2026-12-10", "punteggio": 80},
                      {"data": "2026-12-11", "punteggio": 76}]
    storia2 = checks.aggiorna_storico_punteggio(storia, 90, NOW)
    assert storia2[-1] == {"data": "2026-12-11", "punteggio": 90}
    assert len(storia2) == 2

    # --- integrazioni morte/inutilizzate (casi reali) ---
    entries = [
        # Blink ufficiale disabilitata, 87 entita' residue
        {"domain": "blink", "title": "blink", "entry_id": "e1",
         "state": "not_loaded", "disabled_by": "user",
         "entities_total": 87, "entities_enabled": 0,
         "entities_disabled": 87},
        # SmartThings disabilitata, 33 residue
        {"domain": "smartthings", "title": "Casa", "entry_id": "e2",
         "state": "not_loaded", "disabled": True,
         "entities_total": 33, "entities_enabled": 0,
         "entities_disabled": 33},
        # Home Connect ufficiale non caricata, tutte disabilitate
        {"domain": "home_connect", "title": "Home Connect", "entry_id": "e3",
         "state": "not_loaded", "disabled": False,
         "entities_total": 27, "entities_enabled": 0,
         "entities_disabled": 27},
        # MQTT configurata, non caricata, 0 entita'
        {"domain": "mqtt", "title": "MQTT", "entry_id": "e4",
         "state": "not_loaded", "disabled": False,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
        # caricata ma tutte le entita' disabilitate
        {"domain": "co2signal", "title": "Electricity Maps", "entry_id": "e5",
         "state": "loaded", "disabled": False,
         "entities_total": 2, "entities_enabled": 0,
         "entities_disabled": 2},
        # sana: caricata con entita' attive
        {"domain": "meross_lan", "title": "Basculante", "entry_id": "e6",
         "state": "loaded", "disabled": False,
         "entities_total": 10, "entities_enabled": 8,
         "entities_disabled": 2},
        # sana: caricata senza entita' (strumento di servizio)
        {"domain": "automation_api", "title": "Automation API",
         "entry_id": "e7", "state": "loaded", "disabled": False,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
        # sistema escluso anche se disabilitato con residue
        {"domain": "backup", "title": "Backup", "entry_id": "e8",
         "state": "not_loaded", "disabled": True,
         "entities_total": 6, "entities_enabled": 0,
         "entities_disabled": 6},
        {"domain": "marketplace", "title": "", "entry_id": "e9",
         "state": "loaded", "disabled": False,
         "entities_total": 80, "entities_enabled": 0,
         "entities_disabled": 80},
        # in errore: coperto da integration_error, non duplicare
        {"domain": "shelly", "title": "shellydimmer2", "entry_id": "e10",
         "state": "setup_retry", "disabled": False,
         "entities_total": 7, "entities_enabled": 0,
         "entities_disabled": 7},
        # regressione riavvio 18/12/2026: servizi caricati senza entita'
        # (Jarvis API/Cards) e account Meross caricato senza entita'
        # proprie non sono integrazioni morte
        {"domain": "jarvis_api", "title": "Jarvis API", "entry_id": "e12",
         "state": "LOADED", "disabled": False,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
        {"domain": "jarvis_cards", "title": "Jarvis Cards", "entry_id": "e13",
         "state": "LOADED", "disabled": False,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
        {"domain": "meross_lan", "title": "account", "entry_id": "e14",
         "state": "LOADED", "disabled": False,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
        # disabilitata senza residue: scelta dell'utente, silenzio
        {"domain": "bring", "title": "Bring", "entry_id": "e11",
         "state": "not_loaded", "disabled": True,
         "entities_total": 0, "entities_enabled": 0,
         "entities_disabled": 0},
    ]
    inutilizzate = checks.detect_unused_integrations(entries)
    assert [p["key"] for p in inutilizzate] == [
        "integration_unused:blink:e1",
        "integration_unused:smartthings:e2",
        "integration_unused:home_connect:e3",
        "integration_unused:mqtt:e4",
        "integration_unused:co2signal:e5",
    ], inutilizzate
    assert all(p["tipo"] == "integration_unused" and p["gravita"] == "bassa"
               for p in inutilizzate)
    assert "87 entità residue" in inutilizzate[0]["dettaglio"]
    assert "non caricata" in inutilizzate[3]["dettaglio"]
    assert "nessuna entità attiva" in inutilizzate[4]["dettaglio"]


    # --- installato ma non usato Marketplace (casi reali) ---
    def upd(entity_id, title, version="1.0.0", platform="marketplace"):
        return {"entity_id": entity_id, "title": title,
                "installed_version": version, "platform": platform}

    update_entities = [
        upd("update.bill_tracker", "Bill Tracker", "0.22.0"),
        upd("update.billy", "Billy", "0.22.0"),
        upd("update.blink_live_view_proxy_update", "Blink Live View Proxy", "1.6.0"),
        upd("update.blink_live_view_proxy", "Blink Live View Proxy", "1.6.0"),
        upd("update.midea_air_appliances_lan_update", "Midea Air Appliances (LAN)", "v0.9.8"),
        upd("update.midea_ac_lan_update", "Midea AC LAN", "v2026.11.0"),
        upd("update.mosquitto_broker_update", "Mosquitto broker", "7.1.3", "hassio"),
        upd("update.amira_update", "Amira", "4.8.0", "hassio"),
        upd("update.ha_benchmark_update", "HA Benchmark", "0.8.3", "hassio"),
        upd("update.mariadb_update", "MariaDB", "4.0.0", "hassio"),
        upd("update.home_assistant_matter_hub_update", "Home-Assistant-Matter-Hub", "2.1.0", "hassio"),
        upd("update.mushroom_update", "Mushroom", "v5.4.0"),
        upd("update.button_card_update", "button-card", "v7.1.1"),
        upd("update.card_mod_update", "card-mod", "v4.2.1"),
        upd("update.alexa_media_player_update", "Alexa Media Player", "v5.24.1"),
        upd("update.google_home_update", "Google Home", "v1.18.0"),
        upd("update.home_doctor", "Home Doctor", "v0.5.0"),
        upd("update.home_assistant_core_update", "Home Assistant Core", "2026.12.2", "hassio"),
        # firmware dispositivo: mai segnalato
        upd("update.smart_plug_firmware", "acquario", "8.3.15", "meross_lan"),
    ]
    dashboard = ['{"views":[{"cards":[{"type":"custom:mushroom-light-card"},'
                 '{"type":"custom:button-card"}]}]}']
    attivi = {"bill_tracker", "blink_liveview_proxy", "midea_ac_lan",
              "alexa_media", "matter"}
    mp = checks.detect_marketplace_unused(
        update_entities, attivi, dashboard, recorder_uses_mariadb=False)
    mp_keys = {p["key"] for p in mp}
    assert mp_keys == {
        "marketplace_unused:duplicato:bill_tracker",
        "marketplace_unused:duplicato:blinkliveviewproxy",
        "marketplace_unused:duplicato:midea_lan",
        "marketplace_unused:addon:mosquittobroker",
        "marketplace_unused:addon:amira",
        "marketplace_unused:addon:habenchmark",
        "marketplace_unused:addon:mariadb",
        "marketplace_unused:integrazione:googlehome",
    }, mp_keys
    assert all(p["tipo"] == "marketplace_unused" and p["gravita"] == "bassa"
               for p in mp)
    assert all("Verifica" in p["dettaglio"] or "verifica" in p["dettaglio"]
               for p in mp)
    # card usata non segnalata; senza dashboard lette silenzio sulle card
    mp2 = checks.detect_marketplace_unused(
        [upd("update.swipe_card_update", "Swipe Card", "v5.0.0")],
        set(), [])
    assert mp2 == []
    mp3 = checks.detect_marketplace_unused(
        [upd("update.swipe_card_update", "Swipe Card", "v5.0.0")],
        set(), dashboard)
    assert [p["key"] for p in mp3] == ["marketplace_unused:card:swipecard"]
    assert "dashboard lette" in mp3[0]["dettaglio"]
    # MariaDB ignoto o usato: silenzio; MQTT attivo: silenzio
    mp4 = checks.detect_marketplace_unused(
        [upd("update.mariadb_update", "MariaDB", "4.0.0", "hassio"),
         upd("update.mosquitto_broker_update", "Mosquitto broker", "7.1.3", "hassio")],
        {"mqtt"}, dashboard, recorder_uses_mariadb=None)
    assert mp4 == []

    # --- repository Marketplace per il pulsante Disinstalla ---
    assert checks.marketplace_repository_from_release_url(
        "https://github.com/piitaya/lovelace-mushroom/releases/tag/v5.4.0"
    ) == "piitaya/lovelace-mushroom"
    assert checks.marketplace_repository_from_release_url(
        "https://example.com/x/y") is None
    assert checks.marketplace_repository_from_release_url(None) is None
    mushroom = dict(
        upd("update.mushroom_update", "Mushroom", "v5.4.0"),
        release_url="https://github.com/piitaya/lovelace-mushroom/releases/tag/v5.4.0",
    )
    mp5 = checks.detect_marketplace_unused([mushroom], set(), dashboard)
    # dashboard contiene mushroom-light-card? no: contiene mushroom-? si',
    # "custom:mushroom-light-card" -> usata, silenzio. Senza tag: segnalata.
    assert mp5 == []
    mp6 = checks.detect_marketplace_unused(
        [mushroom], set(), ['{"views":[]}'])
    assert mp6[0]["marketplace_repository"] == "piitaya/lovelace-mushroom"
    # duplicato: niente repository (quale copia rimuovere?)
    dup = [dict(mushroom), dict(mushroom, entity_id="update.mushroom2")]
    mp7 = checks.detect_marketplace_unused(dup, set(), ['{"views":[]}'])
    assert mp7 and "marketplace_repository" not in mp7[0]
    # add-on hassio: niente repository anche con release_url GitHub
    addon = dict(
        upd("update.amira_update", "Amira", "4.8.0", "hassio"),
        release_url="https://github.com/x/amira/releases/tag/1",
    )
    mp8 = checks.detect_marketplace_unused([addon], set(), dashboard)
    assert mp8 and "marketplace_repository" not in mp8[0]


    # --- risorse di sistema ---
    # auto-rilevamento: esatti standard, prefisso dispositivo, IT
    sys_states = [
        state("sensor.processor_use", "95", {}),
        state("sensor.memory_use_percent", "50", {}),
        state("sensor.home_assistant_disk_use_percent", "88", {},
              platform="systemmonitor"),
        state("sensor.temperatura_processore", "72", {}),
        state("sensor.processor_temperature", "unavailable", {}),
    ]
    sensori = checks.resolve_system_sensors(sys_states)
    assert sensori == {
        "cpu": "sensor.processor_use",
        "ram": "sensor.memory_use_percent",
        "disk": "sensor.home_assistant_disk_use_percent",
        # l'esatto standard e' unavailable: vince l'alternativa viva
        "temperature": "sensor.temperatura_processore",
    }, sensori
    # nomi nuovi System Monitor senza suffisso _percent ("Disk usage
    # (%)"): riconosciuti da unita' % + parola chiave; i sensori in
    # GiB, lo swap e le batterie non vengono mai scambiati per %
    nuovi = [
        state("sensor.home_assistant_disk_usage", "45",
              {"unit_of_measurement": "%"}, platform="systemmonitor"),
        state("sensor.home_assistant_disk_use", "11.8",
              {"unit_of_measurement": "GiB"}, platform="systemmonitor"),
        state("sensor.home_assistant_disk_free", "14.6",
              {"unit_of_measurement": "GiB"}, platform="systemmonitor"),
        state("sensor.memory_use", "1.7",
              {"unit_of_measurement": "GiB"}, platform="systemmonitor"),
        state("sensor.swap_use_percent", "3",
              {"unit_of_measurement": "%"}, platform="systemmonitor"),
        state("sensor.blink_cucina_battery", "5",
              {"unit_of_measurement": "%", "device_class": "battery"}),
    ]
    rilevati = checks.resolve_system_sensors(nuovi)
    assert rilevati == {"disk": "sensor.home_assistant_disk_usage"}, rilevati
    # configurato vince; nessun sensore -> vuoto, nessun problema
    assert checks.resolve_system_sensors(
        sys_states, {"cpu": "sensor.mia_cpu"})["cpu"] == "sensor.mia_cpu"
    assert checks.resolve_system_sensors([state("light.x", "on", {})]) == {}
    vuoti, _ = checks.detect_system_resources(
        [state("light.x", "on", {})], NOW, sensors={})
    assert vuoti == []

    def sys_state(cpu="50", ram="50", disk="50", temp="50"):
        return [
            state("sensor.processor_use", cpu, {}),
            state("sensor.memory_use_percent", ram, {}),
            state("sensor.disk_use_percent", disk, {}),
            state("sensor.processor_temperature", temp, {}),
        ]

    sens = checks.resolve_system_sensors(sys_state())
    # picco CPU breve: nessun problema finche' non e' sostenuto
    hist = {}
    for minuti in range(0, 10):
        probs, hist = checks.detect_system_resources(
            sys_state(cpu="95"), NOW + datetime.timedelta(minutes=minuti),
            sensors=sens, history=hist)
        assert probs == [], (minuti, probs)
    # dopo 10 minuti sopra soglia: problema media
    probs, hist = checks.detect_system_resources(
        sys_state(cpu="95"), NOW + datetime.timedelta(minutes=10),
        sensors=sens, history=hist)
    assert [p["key"] for p in probs] == ["system_resource:cpu"], probs
    assert probs[0]["tipo"] == "system_resource"
    assert probs[0]["gravita"] == "media"
    # isteresi: scende a 87 (soglia-3) resta, a 80 si chiude
    probs, hist = checks.detect_system_resources(
        sys_state(cpu="87"), NOW + datetime.timedelta(minutes=11),
        sensors=sens, history=hist)
    assert [p["key"] for p in probs] == ["system_resource:cpu"]
    probs, hist = checks.detect_system_resources(
        sys_state(cpu="80"), NOW + datetime.timedelta(minutes=12),
        sensors=sens, history=hist)
    assert probs == []
    # interruzione nella finestra: niente segnalazione
    hist2 = {}
    for minuti in range(0, 12):
        valore = "50" if minuti == 5 else "96"
        probs, hist2 = checks.detect_system_resources(
            sys_state(ram=valore), NOW + datetime.timedelta(minutes=minuti),
            sensors=sens, history=hist2)
    assert probs == [], probs
    # RAM al 99 sostenuta -> alta
    hist3 = {}
    for minuti in range(0, 11):
        probs, hist3 = checks.detect_system_resources(
            sys_state(ram="99"), NOW + datetime.timedelta(minutes=minuti),
            sensors=sens, history=hist3)
    assert probs[0]["gravita"] == "alta"
    # disco istantaneo: 88 media, 96 alta, isteresi fino a 80
    probs, hist4 = checks.detect_system_resources(
        sys_state(disk="88"), NOW, sensors=sens, history={})
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("system_resource:disk", "media")]
    probs, hist4 = checks.detect_system_resources(
        sys_state(disk="96"), NOW, sensors=sens, history=hist4)
    assert probs[0]["gravita"] == "alta"
    probs, hist4 = checks.detect_system_resources(
        sys_state(disk="82"), NOW, sensors=sens, history=hist4)
    assert [p["key"] for p in probs] == ["system_resource:disk"]
    probs, hist4 = checks.detect_system_resources(
        sys_state(disk="79"), NOW, sensors=sens, history=hist4)
    assert probs == []
    # temperatura: 82 media, 91 alta
    probs, _ = checks.detect_system_resources(
        sys_state(temp="82"), NOW, sensors=sens, history={})
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("system_resource:temperature", "media")]
    probs, _ = checks.detect_system_resources(
        sys_state(temp="91"), NOW, sensors=sens, history={})
    assert probs[0]["gravita"] == "alta"
    # sensore unavailable o escluso: silenzio
    probs, _ = checks.detect_system_resources(
        sys_state(disk="unavailable"), NOW, sensors=sens, history={})
    assert probs == []
    probs, _ = checks.detect_system_resources(
        sys_state(disk="99"), NOW, sensors=sens, history={},
        excluded_entities={"sensor.disk_use_percent"})
    assert probs == []
    # soglie personalizzate
    probs, _ = checks.detect_system_resources(
        sys_state(disk="70"), NOW, sensors=sens, history={},
        disk_threshold=60, disk_critical=65)
    assert probs[0]["gravita"] == "alta"


    # --- baseline persistente: prima scansione senza spam, poi solo
    # problemi davvero nuovi; risolti fuori dalla baseline ---
    def prob(key):
        return {"key": key}

    nuovi, baseline, prima = checks.valuta_baseline(
        [prob("a"), prob("b")], None)
    assert prima and nuovi == [] and baseline == {"a", "b"}
    # riavvio: stessi problemi, nessuna notifica
    nuovi, baseline, prima = checks.valuta_baseline(
        [prob("a"), prob("b")], baseline)
    assert not prima and nuovi == [] and baseline == {"a", "b"}
    # problema nuovo + uno risolto: notifica solo il nuovo, il
    # risolto esce dalla baseline
    nuovi, baseline, _ = checks.valuta_baseline(
        [prob("b"), prob("c")], baseline)
    assert [p["key"] for p in nuovi] == ["c"]
    assert baseline == {"b", "c"}
    # il risolto ricompare: e' di nuovo nuovo
    nuovi, baseline, _ = checks.valuta_baseline(
        [prob("a"), prob("b"), prob("c")], baseline)
    assert [p["key"] for p in nuovi] == ["a"]
    # nessun problema: baseline vuota
    nuovi, baseline, _ = checks.valuta_baseline([], baseline)
    assert nuovi == [] and baseline == set()

    # --- controllo backup (info normalizzata, mock) ---
    def backup_info(**kw):
        base = {
            "disponibile": True,
            "backups": [],
            "agenti": ["backup.local", "google_drive.abc"],
            "retention": {"copies": 3, "days": None},
            "ultimo_automatico_riuscito": None,
            "prossimo_automatico": None,
            "automatico_configurato": True,
            "evento_tipo": "completed",
            "motivo_fallimento": None,
            "protetti": True,
        }
        base.update(kw)
        return base

    def giorni_fa(g):
        return (NOW - datetime.timedelta(days=g)).isoformat()

    # sano: recente, copia Drive, kit confermato -> nessun problema
    sano = backup_info(backups=[
        {"date": giorni_fa(1),
         "agents": ["backup.local", "google_drive.abc"]}])
    assert checks.detect_backup_problems(
        sano, NOW, emergency_kit_confirmed=True) == []
    # kit non confermato + backup cifrati -> promemoria lieve
    probs = checks.detect_backup_problems(sano, NOW)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:emergency_kit", "bassa")]
    assert "non puo' verificarlo" in probs[0]["dettaglio"]
    # backup non cifrati: nessun promemoria kit
    assert checks.detect_backup_problems(
        backup_info(protetti=False, backups=sano["backups"]), NOW) == []
    # nessun backup -> alta, senza duplicare solo_locale
    probs = checks.detect_backup_problems(
        backup_info(), NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:assente", "alta")]
    # vecchio (5 giorni, soglia 3) -> media; molto vecchio -> alta
    vecchio = backup_info(backups=[
        {"date": giorni_fa(5),
         "agents": ["backup.local", "google_drive.abc"]}])
    probs = checks.detect_backup_problems(
        vecchio, NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:vecchio", "media")]
    probs = checks.detect_backup_problems(
        backup_info(backups=[{"date": giorni_fa(10),
                              "agents": ["google_drive.abc"]}]),
        NOW, emergency_kit_confirmed=True)
    assert probs[0]["gravita"] == "alta"
    # soglia eta' 0 = controllo disattivo
    assert checks.detect_backup_problems(
        vecchio, NOW, max_age_days=0,
        emergency_kit_confirmed=True) == []
    # solo locale -> media; disattivabile
    solo_locale = backup_info(backups=[
        {"date": giorni_fa(1), "agents": ["backup.local"]}])
    probs = checks.detect_backup_problems(
        solo_locale, NOW, emergency_kit_confirmed=True)
    assert [p["key"] for p in probs] == ["backup:solo_locale"]
    assert checks.detect_backup_problems(
        solo_locale, NOW, offsite_required=False,
        emergency_kit_confirmed=True) == []
    # copia esterna vecchia ma locale recente
    probs = checks.detect_backup_problems(
        backup_info(backups=[
            {"date": giorni_fa(1), "agents": ["backup.local"]},
            {"date": giorni_fa(9), "agents": ["google_drive.abc"]},
        ]),
        NOW, emergency_kit_confirmed=True)
    assert [p["key"] for p in probs] == ["backup:copia_esterna_vecchia"]
    # automatico non configurato / fallito
    probs = checks.detect_backup_problems(
        backup_info(backups=sano["backups"],
                    automatico_configurato=False),
        NOW, emergency_kit_confirmed=True)
    assert [p["key"] for p in probs] == [
        "backup:automatico_non_configurato"]
    probs = checks.detect_backup_problems(
        backup_info(backups=sano["backups"], evento_tipo="failed",
                    motivo_fallimento="posizione non raggiungibile"),
        NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:automatico_fallito", "alta")]
    assert "posizione non raggiungibile" in probs[0]["dettaglio"]
    # retention: solo se rilevabile e sotto il minimo configurato
    assert checks.detect_backup_problems(
        sano, NOW, emergency_kit_confirmed=True,
        min_retention_copies=3) == []
    probs = checks.detect_backup_problems(
        sano, NOW, emergency_kit_confirmed=True,
        min_retention_copies=7)
    assert [p["key"] for p in probs] == ["backup:retention_bassa"]
    assert checks.detect_backup_problems(
        backup_info(backups=sano["backups"], retention=None),
        NOW, emergency_kit_confirmed=True,
        min_retention_copies=7) == []
    # manager non leggibile: limite dichiarato, nessun dato inventato
    probs = checks.detect_backup_problems(
        {"disponibile": False}, NOW)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:non_verificabile", "bassa")]
    # fallback sensore ultimo automatico riuscito
    probs = checks.detect_backup_problems(
        {"disponibile": False,
         "ultimo_automatico_riuscito": giorni_fa(8)}, NOW)
    assert [p["key"] for p in probs] == ["backup:vecchio"]
    assert checks.detect_backup_problems(
        {"disponibile": False,
         "ultimo_automatico_riuscito": giorni_fa(1)}, NOW) == []
    # diagnostica: fatti + limiti, retention riportata
    diag = checks.diagnostica_backup(sano, NOW)
    assert diag["numero_backup"] == 1
    assert diag["eta_ultimo_backup_giorni"] == 1.0
    assert diag["retention"] == {"copies": 3, "days": None}
    assert "emergency kit" in diag["limiti"]
    # estrazione retention da forme config diverse / assente
    assert checks.estrai_retention(
        {"retention": {"copies": 3, "days": None}}) == {
        "copies": 3, "days": None}
    assert checks.estrai_retention(
        {"automatic_backup": {"retention": {"days": 14}}}) == {
        "copies": None, "days": 14}
    assert checks.estrai_retention({"agents": {}}) is None
    assert checks.estrai_retention(None) is None
    # retention globale vince su quella per-posizione; se globale
    # vuota si ripiega su quella per-posizione
    assert checks.estrai_retention({
        "agents": {"google_drive.abc": {
            "protected": True,
            "retention": {"copies": 3, "days": None}}},
        "retention": {"copies": 7, "days": None}}) == {
        "copies": 7, "days": None}
    assert checks.estrai_retention({
        "agents": {"google_drive.abc": {
            "protected": True,
            "retention": {"copies": 3, "days": None}}},
        "retention": {"copies": None, "days": None}}) == {
        "copies": 3, "days": None}

    # --- errori per posizione: limite di verifica, non problema ---
    # Drive non leggibile e nessuna copia esterna vista: NON
    # "solo locale", ma non verificabile lieve
    probs = checks.detect_backup_problems(
        backup_info(backups=solo_locale["backups"],
                    agenti_in_errore=["google_drive.abc"]),
        NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:copia_esterna_non_verificabile", "bassa")]
    # elenco vuoto ma posizione in errore: NON "nessun backup"
    probs = checks.detect_backup_problems(
        backup_info(agenti_in_errore=["google_drive.abc"]),
        NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:non_verificabile", "bassa")]
    # copia esterna leggibile vecchia + Drive in errore: limite
    probs = checks.detect_backup_problems(
        backup_info(backups=[
            {"date": giorni_fa(1), "agents": ["backup.local"]},
            {"date": giorni_fa(9), "agents": ["google_drive.abc"]},
        ], agenti_in_errore=["google_drive.abc"]),
        NOW, emergency_kit_confirmed=True)
    assert [(p["key"], p["gravita"]) for p in probs] == [
        ("backup:copia_esterna_non_verificabile", "bassa")]
    # elenco vecchio ma sensore automatico recente: nessun falso
    # "vecchio" (evidenza piu' recente vince)
    assert checks.detect_backup_problems(
        backup_info(backups=vecchio["backups"],
                    ultimo_automatico_riuscito=giorni_fa(1),
                    agenti_automatici=["backup.local",
                                       "google_drive.abc"]),
        NOW, emergency_kit_confirmed=True) == []
    # diagnostica dichiara elenco parziale e posizioni in errore
    diag = checks.diagnostica_backup(
        backup_info(backups=sano["backups"],
                    agenti_in_errore=["google_drive.abc"]), NOW)
    assert diag["agenti_in_errore"] == ["google_drive.abc"]
    assert diag["elenco_parziale"] is True
    assert "google_drive.abc" in diag["limiti"]


    # --- setup guidato ---
    entries_setup = [
        {"domain": "appliance_monitor", "title": "Lavatrice",
         "entry_id": "a1", "config": {
             "entry_kind": "appliance", "notify_finish": True,
             "notify_service": "", "offline_alarm_enabled": False}},
        {"domain": "appliance_monitor", "title": "Casa",
         "entry_id": "a2", "config": {"entry_kind": "home"}},
        {"domain": "giardino", "title": "Giardino", "entry_id": "g1",
         "config": {"notify_service": "notify.casa", "zones": [
             {"name": "Prato", "flow_lpm": None},
             {"name": "Orto", "flow_lpm": 12}]}},
        {"domain": "indici_energia", "title": "Indici", "entry_id": "i1",
         "config": {"notify_service": "notify.casa",
                    "scadenza_tariffa_luce": "2020-01-01"}},
        {"domain": "fracarro_defender", "title": "Allarme",
         "entry_id": "f1", "disabled": True,
         "config": {"notify_service": ""}},
        {"domain": "caleffi_code", "title": "Caleffi", "entry_id": "c1",
         "config": {"notify_service": "notify.casa"}},
    ]
    voci = checks.setup_checklist(
        entries_setup, NOW,
        backup={"disponibile": True, "automatico_configurato": False,
                "posizioni_note": ["backup.local"],
                "ultima_copia_altra_posizione": None})
    per_key = {v["key"]: v for v in voci}
    assert per_key["setup:notify:a1"]["stato"] == "da_configurare"
    assert per_key["setup:offline:a1"]["stato"] == "da_configurare"
    assert "setup:offline:a2" not in per_key  # voce Casa esclusa
    assert per_key["setup:portata:g1:Prato"]["stato"] == "da_configurare"
    assert per_key["setup:portata:g1:Orto"]["stato"] == "ok"
    assert per_key["setup:scadenza_tariffa_luce:i1"]["gravita"] == "media"
    assert per_key["setup:scadenza_tariffa_gas:i1"]["stato"] ==         "da_configurare"
    assert "setup:notify:f1" not in per_key  # entry disabilitata
    assert per_key["setup:notify:c1"]["stato"] == "ok"
    assert per_key["setup:backup:automatico"]["gravita"] == "alta"
    assert per_key["setup:backup:fuori_sistema"]["stato"] == \
        "da_configurare"
    probs_setup = checks.setup_problems(voci)
    # aggregati per integrazione, solo alta/media (portata/prezzo no)
    assert {p["key"] for p in probs_setup} == {
        "setup_incompleto:Appliance Monitor",
        "setup_incompleto:Indici Energia",
        "setup_incompleto:Home Doctor"}
    # controllo backup spento dichiarato, nessun dato inventato
    voci2 = checks.setup_checklist([], NOW, backup_controllo_attivo=False)
    assert [v["key"] for v in voci2] == ["setup:backup:controllo_spento"]
    # elenco non leggibile ma automatico provato dai sensori:
    # automatico ok, solo copia esterna non verificabile
    voci3 = checks.setup_checklist([], NOW, backup={
        "disponibile": False, "automatico_configurato": True,
        "posizioni_note": [], "ultima_copia_altra_posizione": None})
    per_key3 = {v["key"]: v for v in voci3}
    assert per_key3["setup:backup:automatico"]["stato"] == "ok"
    assert per_key3["setup:backup:fuori_sistema"]["stato"] == \
        "non_verificabile"
    assert "setup:backup:non_verificabile" not in per_key3
    # Drive in errore: copia esterna non verificabile, non da
    # configurare
    voci4 = checks.setup_checklist([], NOW, backup={
        "disponibile": True, "automatico_configurato": True,
        "posizioni_note": ["backup.local", "google_drive.abc"],
        "agenti_in_errore": ["google_drive.abc"],
        "ultima_copia_altra_posizione": None})
    per_key4 = {v["key"]: v for v in voci4}
    assert per_key4["setup:backup:fuori_sistema"]["stato"] == \
        "non_verificabile"
    assert per_key4["setup:backup:automatico"]["stato"] == "ok"

    # --- health check ---
    esito = checks.health_check(
        [state("alarm_control_panel.casa", "unavailable"),
         state("light.ok", "unavailable"),
         state("lock.porta", "unavailable", {"restored": True}),
         state("sensor.x", "1")],
        [{"domain": "mqtt", "title": "MQTT", "state": "setup_retry"},
         {"domain": "ignore_me", "title": "X", "state": "not_loaded",
          "source": "ignore"},
         {"domain": "ok_int", "title": "OK", "state": "loaded"}],
        known_entities={"sensor.x", "alarm_control_panel.casa"},
        dashboards=[{"nome": "Home", "config": {"views": [
            {"cards": [{"entity": "sensor.mancante"},
                       {"entity": "sensor.x"}]}]}}],
        frontend=[
            {"domain": "jarvis_cards", "nome": "Jarvis Cards",
             "manifest": "0.3.32", "const_version": "0.3.31"},
            {"domain": "giardino", "nome": "Giardino",
             "manifest": "0.1.8", "const_version": "0.1.8"}])
    sez = esito["sezioni"]
    assert [c["entity_id"] for c in
            sez["entita_critiche_unavailable"]] == [
                "alarm_control_panel.casa"]
    assert [c["domain"] for c in sez["componenti_non_caricati"]] == ["mqtt"]
    assert sez["riferimenti_dashboard_rotti"] == [
        {"dashboard": "Home", "entita": ["sensor.mancante"]}]
    assert [v["allineate"] for v in sez["versioni_frontend"]] == \
        [False, True]
    assert esito["ok"] is False and esito["problemi"] == 4
    probs_health = checks.health_problems(esito)
    assert {p["key"] for p in probs_health} == {
        "health:critiche_unavailable", "health:dashboard_rotte",
        "health:versioni:jarvis_cards"}
    # tutto a posto / non leggibile dichiarato
    esito_ok = checks.health_check([], [], dashboards=None,
                                   frontend=None)
    assert esito_ok["ok"] is True and len(esito_ok["limiti"]) == 2

    # Scheda Sistema: sensori dettaglio System Monitor italiani reali.
    dettaglio = checks.resolve_system_detail_sensors([
        state("sensor.system_monitor_utilizzo_swap", "1.1",
              {"unit_of_measurement": "%"}, platform="systemmonitor"),
        state("sensor.system_monitor_utilizzo_della_memoria", "1586",
              {"unit_of_measurement": "MiB"}, platform="systemmonitor"),
        state("sensor.system_monitor_utilizzo_della_memoria_2", "20.5",
              {"unit_of_measurement": "%"}, platform="systemmonitor"),
        state("sensor.system_monitor_memoria_libera", "6137",
              {"unit_of_measurement": "MiB"}, platform="systemmonitor"),
        state("sensor.system_monitor_utilizzo_del_disco", "12.2",
              {"unit_of_measurement": "GiB"}, platform="systemmonitor"),
        state("sensor.system_monitor_spazio_libero_su_disco", "14.2",
              {"unit_of_measurement": "GiB"}, platform="systemmonitor"),
        state("sensor.system_monitor_carico_1_min", "0.01", {},
              platform="systemmonitor"),
        state("sensor.system_monitor_carico_5_min", "0.04", {},
              platform="systemmonitor"),
        state("sensor.system_monitor_carico_15_min", "0", {},
              platform="systemmonitor"),
        state("sensor.system_monitor_tempo_di_attivita",
              "2026-12-03T14:55:00+01:00",
              {"device_class": "timestamp"}, platform="systemmonitor"),
    ])
    assert dettaglio == {
        "swap": "sensor.system_monitor_utilizzo_swap",
        "memory_used": "sensor.system_monitor_utilizzo_della_memoria",
        "memory_free": "sensor.system_monitor_memoria_libera",
        "disk_used": "sensor.system_monitor_utilizzo_del_disco",
        "disk_free": "sensor.system_monitor_spazio_libero_su_disco",
        "load_1": "sensor.system_monitor_carico_1_min",
        "load_5": "sensor.system_monitor_carico_5_min",
        "load_15": "sensor.system_monitor_carico_15_min",
        "last_boot": "sensor.system_monitor_tempo_di_attivita",
    }, dettaglio


    print(f"OK: {len(problems)} problemi rilevati come atteso")
    for p in problems:
        print(f" - [{p['gravita']}] {p['tipo']}: {p['nome']} — {p['dettaglio']}")


if __name__ == "__main__":
    main()
