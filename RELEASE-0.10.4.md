# Home Doctor 0.10.4

- **Editor visivo della card** (`getConfigElement`): titolo ed entity
  opzionale del sensore problemi si impostano dal selettore card, senza
  YAML. Chiavi non gestite dall'editor sono preservate; titolo
  predefinito ed entity vuota (ricerca automatica del sensore) non
  vengono scritti nella configurazione.
- **Selettore card**: anteprima attiva (`preview: true`), descrizione
  aggiornata, registrazione senza doppioni se lo script viene
  rieseguito nella stessa sessione; stub con il solo titolo.
- Versioni allineate: manifest, `FRONTEND_VERSION`, card e pannello
  (tag `home-doctor-panel-0-10-4`) a 0.10.4.
- Nessuna modifica a pannello, controlli, servizi o permessi admin.
