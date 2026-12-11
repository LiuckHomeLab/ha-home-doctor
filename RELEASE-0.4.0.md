## Home Doctor 0.4.0 — integrazioni morte o inutilizzate

### Novità

- **Nuovo controllo: integrazioni morte o inutilizzate** (categoria
  Sistema, gravità bassa). Segnala:
  - integrazioni **disabilitate** che hanno ancora entità residue nel
    registro (es. la vecchia integrazione Blink sostituita dal proxy);
  - integrazioni **configurate ma non caricate** e senza entità attive
    (es. MQTT mai avviata);
  - integrazioni **caricate ma con tutte le entità disabilitate**.
- Il suggerimento nel pannello indica dove rimuoverle:
  Impostazioni → Dispositivi e servizi.
- Controllo **disattivabile** in configurazione/opzioni
  ("Segnala integrazioni morte o inutilizzate", predefinito attivo).

### Note

- I domini core/di sistema senza entità per design (backup, analytics,
  marketplace, Supervisor, recorder, frontend e simili) sono esclusi.
- Le integrazioni già segnalate in errore non vengono duplicate.
- Un'integrazione caricata senza entità (strumenti frontend o di
  servizio) non viene segnalata: potrebbe lavorare in silenzio.
