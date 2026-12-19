# Home Doctor 0.10.0

- **Sistema dentro Home Doctor**: il pannello ha ora schede
  **Problemi · Setup · Salute · Sistema** con badge. Setup guidato e
  Health check escono dalla coda della pagina Problemi.
- **Scheda Sistema**: gauge CPU, RAM, Temp. CPU e Swap con soglie
  70/90, 65/80 e 50/80 e stato scritto; dettagli RAM utilizzata/libera,
  disco utilizzato/libero, carico 1/5/15 minuti e ultimo avvio;
  grafici CPU+RAM e Temperatura delle ultime 24 ore letti dallo
  storico reale di Home Assistant. Sensori System Monitor
  auto-rilevati con nomi inglesi/italiani o configurati nelle opzioni;
  sensori mancanti dichiarati, nessun dato inventato. La vecchia
  plancia Sistema non serve più (eliminazione separata, con backup).
- **Solo amministratori**: pannello registrato con
  `require_admin=True`, guardia nel frontend e servizi Home Doctor
  (ignora/ripristina/disinstalla/setup/health) protetti lato server.
- Versioni allineate: manifest, `FRONTEND_VERSION` e commenti versione
  di pannello e card a 0.10.0.
