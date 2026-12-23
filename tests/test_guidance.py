"""Test diagnostica guidata (fase 5), senza Home Assistant.

Verifica: mapping tipo -> guida completa e prudente, solo azioni
sicure, ricarica solo se davvero sicura e con conferma, target
giusti (dispositivo/integrazione/pagina), retrocompatibilita' dei
campi storici, permessi admin lato server per il nuovo servizio.
"""

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent.parent
COMP = ROOT / "custom_components/home_doctor"

spec = importlib.util.spec_from_file_location(
    "checks", COMP / "checks.py")
checks = importlib.util.module_from_spec(spec)
sys.modules["checks"] = checks
spec.loader.exec_module(checks)

TIPI = [
    "unavailable", "unknown", "ghost", "battery_low",
    "battery_draining", "automation_unavailable", "broken_reference",
    "automation_never_run", "automation_stale", "integration_error",
    "integration_unused", "marketplace_unused", "update_pending",
    "system_resource", "backup", "setup_incompleto", "health_check",
]

# Azioni che la guida non deve mai proporre: comandi sensibili,
# installazioni/rimozioni/riavvii automatici.
AZIONI_VIETATE = {
    "install_update", "uninstall", "delete", "remove", "restart",
    "turn_off", "turn_on", "disattiva", "disinstalla", "reboot",
    "shutdown", "call_service",
}
KINDS_SICURE = {
    "open_entity", "open_device", "open_automation", "open_page",
    "open_integration", "open_panel_tab", "open_marketplace",
    "recheck", "ignore", "reload_integration",
}


def problema(tipo, **extra):
    base = {
        "key": f"{tipo}:x",
        "tipo": tipo,
        "entity_id": "sensor.esempio",
        "nome": "Esempio",
        "dettaglio": "Dettaglio di esempio",
        "gravita": "media",
        "da_quando": None,
        "dispositivo": None,
        "entita": ["sensor.esempio"],
    }
    base.update(extra)
    return base


def main():
    # --- ogni tipo principale ha guida completa e prudente ---
    for tipo in TIPI:
        (arricchito,) = checks.arricchisci_problemi([problema(tipo)])
        guida = arricchito["guidance"]
        for campo in ("summary", "impact", "likely_cause"):
            assert guida[campo] and len(guida[campo]) > 20, (tipo, campo)
        assert guida["steps"], tipo
        assert all(passo.strip() for passo in guida["steps"]), tipo
        # Causa prudente: mai presentata come certezza.
        causa = guida["likely_cause"].lower()
        assert any(parola in causa for parola in (
            "potrebbe", "di solito", "non si può", "normale",
            "temporaneo", "manca", "resta", "effetto")), (tipo, causa)
        verifica = arricchito["verify"]
        assert verifica["label"] == "Verifica dopo l'azione", tipo
        assert verifica["description"], tipo
        assert verifica["action_id"] == "recheck", tipo
        azioni = arricchito["actions"]
        kinds = [a["kind"] for a in azioni]
        assert "recheck" in kinds and "ignore" in kinds, (tipo, kinds)
        for azione in azioni:
            assert azione["kind"] in KINDS_SICURE, (tipo, azione)
            assert azione["id"] not in AZIONI_VIETATE, (tipo, azione)
            assert azione["safe"] is True, (tipo, azione)
            assert azione["label"], (tipo, azione)
        # Senza contesto noto niente ricarica inventata.
        assert "reload_integration" not in kinds, tipo

    # --- retrocompatibilita': campi storici intatti, input non mutato ---
    originale = problema("unavailable")
    copia = dict(originale)
    (arricchito,) = checks.arricchisci_problemi([originale])
    assert originale == copia and "guidance" not in originale
    for campo, valore in copia.items():
        assert arricchito[campo] == valore, campo
    # Idempotente: riarricchire da' lo stesso risultato.
    (di_nuovo,) = checks.arricchisci_problemi([arricchito])
    assert di_nuovo == arricchito

    # --- target giusti ---
    (p,) = checks.arricchisci_problemi([problema(
        "unavailable", entity_id="light.cucina", device_id="dev1")],
        {"light.cucina": {"integration_domain": "shelly",
                          "config_entry_id": "e1"}})
    kinds = {a["kind"]: a for a in p["actions"]}
    assert kinds["open_device"]["target"] == "dev1"
    assert kinds["open_integration"]["target"] == \
        "/config/integrations/integration/shelly"
    assert p["config_entry_id"] == "e1"

    (p,) = checks.arricchisci_problemi([problema(
        "broken_reference", entity_id="automation.casa",
        automation_id="123")])
    kinds = {a["kind"]: a for a in p["actions"]}
    assert kinds["open_automation"]["target"] == "123"

    attese_pagina = {
        "backup": "/config/backup",
        "update_pending": "/config/updates",
        "ghost": "/config/entities",
    }
    for tipo, pagina in attese_pagina.items():
        (p,) = checks.arricchisci_problemi([problema(tipo)])
        targets = [a.get("target") for a in p["actions"]]
        assert pagina in targets, (tipo, targets)
    for tipo, scheda in (("setup_incompleto", "setup"),
                         ("health_check", "salute"),
                         ("system_resource", "sistema")):
        (p,) = checks.arricchisci_problemi([problema(tipo)])
        targets = [a.get("target") for a in p["actions"]
                   if a["kind"] == "open_panel_tab"]
        assert targets == [scheda], (tipo, targets)
    # Pseudo-entita' config_entry.* mai aperta come entita'.
    (p,) = checks.arricchisci_problemi([problema(
        "setup_incompleto", entity_id="config_entry.setup", entita=[])])
    assert "open_entity" not in [a["kind"] for a in p["actions"]]

    # --- ricarica: solo errore di avvio, non core, con conferma ---
    def ricarica(domain, stato, entry="e1"):
        (p,) = checks.arricchisci_problemi([problema(
            "integration_error", entity_id=f"config_entry.{domain}",
            entita=[], config_entry_id=entry,
            integration_domain=domain, integration_state=stato)])
        return [a for a in p["actions"]
                if a["kind"] == "reload_integration"]

    assert ricarica("shelly", "setup_error")
    assert ricarica("shelly", "setup_retry")
    azione = ricarica("shelly", "setup_error")[0]
    assert azione["requires_confirmation"] is True
    assert azione["target"] == "e1"
    for domain, stato in (
            ("shelly", "migration_error"), ("shelly", "failed_unload"),
            ("shelly", "loaded"), ("home_doctor", "setup_error"),
            ("recorder", "setup_error"), ("backup", "setup_retry"),
            ("", "setup_error"), ("shelly", None)):
        assert not ricarica(domain, stato), (domain, stato)
    assert not ricarica("shelly", "setup_error", entry=None)
    assert checks.ricarica_integrazione_sicura("shelly", "setup_error")
    assert not checks.ricarica_integrazione_sicura("hassio", "setup_error")
    assert not checks.ricarica_integrazione_sicura("shelly", "loaded")

    # Il rilevatore errori passa contesto vero (entry/dominio/stato).
    errori = checks.detect_integration_errors([{
        "domain": "shelly", "title": "Shelly", "entry_id": "e9",
        "state": "setup_retry", "disabled": False}])
    assert errori[0]["config_entry_id"] == "e9"
    assert errori[0]["integration_domain"] == "shelly"
    assert errori[0]["integration_state"] == "setup_retry"
    (p,) = checks.arricchisci_problemi(errori)
    assert "reload_integration" in [a["kind"] for a in p["actions"]]

    # Tipo sconosciuto: guida generica prudente, azioni sicure.
    (p,) = checks.arricchisci_problemi([problema("tipo_nuovo")])
    assert p["guidance"]["summary"] and p["verify"]["description"]
    assert {a["kind"] for a in p["actions"]} <= KINDS_SICURE

    # --- permessi: servizio ricarica solo admin, rivalidato ---
    init = (COMP / "__init__.py").read_text()
    assert '"ricarica_integrazione"' in init
    assert init.count("await _require_admin(hass, call)") >= 6
    assert "require_admin=True" in init  # pannello solo admin
    coord = (COMP / "coordinator.py").read_text()
    for frammento in ("async_reload_integration", "user.is_admin",
                      "ricarica_integrazione_sicura",
                      "requires_confirmation",
                      "arricchisci_problemi(problems, contesto_entita)"):
        assert frammento in coord, frammento
    services = (COMP / "services.yaml").read_text()
    assert "ricarica_integrazione:" in services

    print(f"OK: diagnostica guidata {len(TIPI)} tipi, azioni sicure, "
          "ricarica solo con conferma, permessi admin")


if __name__ == "__main__":
    main()
