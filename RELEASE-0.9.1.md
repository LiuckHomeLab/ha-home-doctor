# Home Doctor 0.9.1

- **Pannello: sezioni Setup guidato e Health check** (parte visiva della
  0.9.0, render approvato): sotto l'elenco problemi, card raggio 16 con
  chip stato scritti per esteso (OK / Da configurare / Non verificabile),
  dettaglio e dove andare a sistemare ogni voce; health check con card
  per entità critiche non disponibili, componenti non caricati,
  riferimenti rotti nelle dashboard e versioni frontend/card non
  allineate (con la nota sulla card vecchia in cache sul telefono),
  limiti dichiarati e riga "nessun problema rilevato" quando è tutto a
  posto. In testata il riepilogo aggiunge **Setup: N da configurare** e
  **Health check: N problemi** quando i dati ci sono; a controllo non
  eseguito o disattivato nessuna sezione e nessun falso "Tutto ok".
- **Fix entità setup/health**: nella 0.9.0 le piattaforme sensor,
  binary_sensor e button citavano le classi delle nuove entità
  (`sensor.home_doctor_setup_da_completare`,
  `sensor.home_doctor_health_check`,
  `binary_sensor.home_doctor_setup_incompleto`,
  `binary_sensor.home_doctor_health_check_problemi`,
  `button.home_doctor_health_check_ora`) senza definirle: ora sono
  implementate (valore = voci da configurare / problemi health check,
  checklist/sezioni/limiti negli attributi, binary "problem" per voci
  medie/alte e per problemi health check, pulsante che riesegue la
  scansione completa).
- **Card Lovelace**: la categoria Sistema conta ora anche
  setup/health, backup e risorse di sistema, come nel pannello.
- Aggiunto il workflow di release automatica (tag/release da
  `manifest.json` + `RELEASE-<versione>.md`), come nelle altre
  integrazioni.
- Versioni allineate ovunque: manifest, `FRONTEND_VERSION` e commenti
  versione di pannello e card a 0.9.1.
