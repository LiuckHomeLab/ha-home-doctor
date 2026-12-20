# Home Doctor 0.10.1

- **Fix lettura backup**: l'elenco copie si legge ora dall'API reale
  del manager backup di Home Assistant
  (`await manager.async_get_backups()`, posizioni in
  `manager.backup_agents`, configurazione in `manager.config.data`).
  Prima Home Doctor cercava attributi sincroni inesistenti e
  segnalava il backup come "non verificabile" anche con backup
  automatico attivo e copia su Google Drive funzionante.
- **Problema vero vs limite di verifica**: se una posizione
  (es. Google Drive) non è leggibile in una scansione, Home Doctor
  dichiara la copia esterna "non verificabile" con gravità bassa
  invece di segnalare "solo locale" o "nessun backup" come fatti
  accertati. La diagnostica backup dichiara elenco parziale e
  posizioni in errore. Nella checklist Setup, se i sensori provano
  il backup automatico attivo, quella voce risulta ok e resta non
  verificabile solo la copia fuori dal sistema.
- Letto anche l'evento backup automatico con entity_id localizzato
  italiano (`event.backup_backup_automatico`), retention globale
  preferita a quella per-posizione e backup automatico configurato
  letto da `automatic_backups_configured`.
- Pannello: pulsante hamburger per aprire la barra laterale di
  Home Assistant su mobile; nessun pulsante Home separato.
- Versioni allineate: manifest, `FRONTEND_VERSION` e commenti
  versione di pannello e card a 0.10.1.
