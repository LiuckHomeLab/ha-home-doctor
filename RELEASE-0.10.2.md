# Home Doctor 0.10.2

- Pannello: tag versionato (`home-doctor-panel-0-10-2`), così dopo un aggiornamento la sessione frontend non resta sulla classe vecchia già registrata; registrazioni card/pannello protette da `customElements.get`.
- CI: controllo automatico di allineamento versioni manifest / `FRONTEND_VERSION` / banner JS, registrazione risorsa con `?v=` e tag pannello (`scripts/check_card_versions.py`).
- Compatibilità invariata: domain, entity_id, tipo card, percorso pannello e configurazioni esistenti non cambiano.
