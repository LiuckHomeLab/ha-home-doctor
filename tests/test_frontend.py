"""Test standalone parte visiva setup/health (senza Home Assistant).

Guardie di rilascio: versioni allineate (manifest, FRONTEND_VERSION,
commenti JS), sezioni setup/health presenti nel pannello, categoria
Sistema della card allineata al pannello e classi entita' citate nelle
piattaforme davvero definite (regressione 0.9.0).
"""

import ast
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).parent.parent
COMP = ROOT / "custom_components/home_doctor"


def main():
    manifest = json.loads((COMP / "manifest.json").read_text())
    version = manifest["version"]
    const = (COMP / "const.py").read_text()
    m = re.search(r'FRONTEND_VERSION = "([^"]+)"', const)
    assert m and m.group(1) == version, "FRONTEND_VERSION != manifest"

    panel = (COMP / "frontend/home-doctor-panel.js").read_text()
    card = (COMP / "frontend/home-doctor-card.js").read_text()
    for nome, js in (("panel", panel), ("card", card)):
        m = re.search(r"v(\d+\.\d+\.\d+)", js.splitlines()[0])
        assert m and m.group(1) == version, f"versione {nome} != manifest"

    # Schede Problemi/Setup/Salute/Sistema nel pannello.
    for scheda in ("problemi", "setup", "salute", "sistema"):
        assert f'data-pane="{scheda}"' in panel
    assert 'id="setup"' in panel and 'id="salute"' in panel
    assert 'id="sistema"' in panel
    assert "history/history_during_period" in panel
    assert "_gaugeSistema" in panel and "_renderSistema" in panel
    # Tutto Home Doctor solo admin: pannello, guardia frontend, servizi.
    init = (COMP / "__init__.py").read_text()
    assert "require_admin=True" in init
    assert "require_admin=False" not in init
    assert init.count("await _require_admin(hass, call)") >= 6
    assert "user?.is_admin" in panel
    for testo in ("Setup guidato", "Health check post-aggiornamento",
                  "Da configurare", "Non verificabile",
                  "nessun problema rilevato", "Setup: ",
                  "Health check: ", "card vecchia dalla cache"):
        assert testo in panel, f"manca nel pannello: {testo}"
    # Niente falso "Tutto ok" a health non eseguito (sezioni vuote).
    assert "Object.keys(health.sezioni).length" in panel

    # Diagnostica guidata: card con impatto/causa/passi/verifica,
    # azioni sicure dal backend, ricontrollo con esito, ricarica
    # solo con conferma, loading/errori in pagina, form intatto.
    for testo in ("Impatto", "Possibile causa", "Cosa fare",
                  "Verifica dopo l'azione", "Ricontrolla ora",
                  "Confermi ricarica?", "ricarica_integrazione",
                  "Carico i problemi", "Dati non disponibili",
                  "Verifica completata", "ancora presente",
                  "_ricercaTesto", "setSelectionRange",
                  "data-azione=\"apri-dispositivo\"",
                  "data-azione=\"apri-pagina\"",
                  "data-azione=\"ricontrolla\""):
        assert testo in panel, f"manca nel pannello guidato: {testo}"
    assert "p.guidance" in panel and "p.actions" in panel
    assert "p.verify" in panel
    # La guida non propone mai comandi sensibili automatici.
    for vietato in ("install_update", "homeassistant.restart",
                    "homeassistant.stop"):
        assert vietato not in panel, vietato

    # Regola pannelli: solo hamburger barra laterale HA.
    assert "ha-menu-button" in panel
    assert "hass-toggle-menu" in panel
    assert "home-btn" not in panel and "⌂ Home" not in panel

    # Categoria Sistema della card = tipi del pannello.
    for tipo in ("setup_incompleto", "health_check", "backup",
                 "system_resource"):
        assert f'"{tipo}"' in panel and f'"{tipo}"' in card, tipo

    # Ogni classe citata in async_setup_entry e' definita nel modulo.
    for piattaforma in ("sensor", "binary_sensor", "button"):
        tree = ast.parse((COMP / f"{piattaforma}.py").read_text())
        definite = {n.name for n in tree.body
                    if isinstance(n, ast.ClassDef)}
        citate = set()
        for nodo in ast.walk(tree):
            if isinstance(nodo, ast.Call) and isinstance(
                    nodo.func, ast.Name) and nodo.func.id[0].isupper():
                citate.add(nodo.func.id)
        mancanti = {c for c in citate
                    if c not in definite and c != "DeviceInfo"}
        assert not mancanti, f"{piattaforma}: classi non definite {mancanti}"

    # Entita' setup/health con suggested_object_id attesi (README).
    attesi = {
        "sensor.py": ("setup_da_completare", "health_check"),
        "binary_sensor.py": ("setup_incompleto", "health_check_problemi"),
        "button.py": ("health_check_ora",),
    }
    for file, ids in attesi.items():
        testo = (COMP / file).read_text()
        for object_id in ids:
            assert f'_attr_suggested_object_id = "{object_id}"' in testo, \
                f"{file}: manca {object_id}"
        assert "self.suggested_object_id =" not in testo

    # Regressione 0.9.1: ogni CONF_/DEFAULT_ usato nel coordinator deve
    # essere importato da const.py (NameError -> entita' unavailable).
    coord = (COMP / "coordinator.py").read_text()
    tree = ast.parse(coord)
    importati = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "const"
        for alias in node.names
    }
    usati = {
        node.id for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id.startswith(("CONF_", "DEFAULT_"))
    }
    assert usati <= importati, f"coordinator: non importati {usati-importati}"

    # Regressione backup: l'elenco copie si legge con
    # await manager.async_get_backups() e le posizioni da
    # manager.backup_agents; gli attributi sincroni
    # manager.backups/manager.agents non esistono in HA e
    # rendevano il controllo sempre "non verificabile".
    assert "async_get_backups" in coord
    assert "backup_agents" in coord
    assert "automatic_backups_configured" in coord
    assert "backup_automatico" in coord  # evento localizzato it

    # Editor visivo card + selettore con anteprima e stub sensato.
    assert "static getConfigElement()" in card
    assert 'document.createElement("home-doctor-card-editor")' in card
    assert 'customElements.define("home-doctor-card-editor"' in card
    for campo in ("title", "entity"):
        assert f'name: "{campo}"' in card, campo
    assert "{ ...(config || {}) }" in card  # chiavi ignote preservate
    assert "delete out[f.name]" in card     # vuoti/default rimossi
    assert "preview: true" in card
    assert 'name: "Home Doctor"' in card
    assert 'return { title: "Home Doctor" };' in card
    assert 'customCards.some((c) => c.type === "home-doctor-card")' in card

    print(f"OK: frontend/setup-health v{version} coerenti")


if __name__ == "__main__":
    main()
