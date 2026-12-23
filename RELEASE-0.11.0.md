# Home Doctor 0.11.0 — diagnostica guidata

- **Ogni problema è guidato**: la card spiega in parole semplici cosa
  significa, che **impatto** ha, la **possibile causa** (formulata con
  prudenza, mai come certezza), i **passi consigliati** e come
  **verificare dopo l'azione**. Vale per tutti i tipi: dispositivi non
  raggiungibili, sensori sconosciuti, batterie, automazioni,
  riferimenti rotti, integrazioni, Marketplace, aggiornamenti, backup,
  risorse di sistema, setup, health check ed entità fantasma.
- **Azioni solo sicure**: apri la pagina giusta (dispositivo, entità,
  automazione, integrazione, Backup, Aggiornamenti, elenco entità,
  scheda Setup/Salute/Sistema), **Ricontrolla ora** e
  ignora/ripristina. Niente aggiornamenti, riavvii, spegnimenti o
  rimozioni proposti dalla guida.
- **Verifica con esito**: dopo «Ricontrolla ora» (o dopo la ricarica)
  il pannello aspetta il nuovo controllo e mostra in card se il
  problema è ancora presente, oppure conferma che non è più segnalato.
  Se nessun esito arriva, lo dice invece di restare in attesa muta.
- **Ricarica integrazione solo se sicura**: proposta solo per
  integrazioni già in errore di avvio (`setup_error`/`setup_retry`),
  mai per integrazioni di sistema, sempre con conferma esplicita nel
  pannello e rivalidazione lato server (solo amministratori, problema
  ancora presente, stato tuttora ricaricabile). Nuovo servizio
  `home_doctor.ricarica_integrazione`, solo admin come tutti gli altri.
- **Backend retrocompatibile**: ogni problema porta i campi aggiuntivi
  `guidance` (spiegazione, impatto, causa probabile, passi), `actions`
  (azioni sicure con target) e `verify`; i campi storici sono
  invariati. Il contesto dispositivo/integrazione viene dal registry
  per aprire le pagine giuste.
- **Pannello**: caricamento immediato con messaggio, errore in pagina
  se i dati non arrivano, ricerca/filtri mai cancellati da un
  aggiornamento dati (testo, cursore e focus conservati), errori delle
  azioni mostrati in pagina. Resta tutto solo amministratori.
- Versioni allineate: manifest, `FRONTEND_VERSION`, card e pannello
  (tag `home-doctor-panel-0-11-0`) a 0.11.0.
