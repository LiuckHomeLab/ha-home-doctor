## Home Doctor 0.2.0 — pannello ridisegnato

Il pannello in barra laterale non è più un elenco: è una pagina
leggibile a colpo d'occhio.

### Novità

- **Punteggio salute casa** 0-100 con anello colorato e frase
  riassuntiva ("La casa sta bene" / "Qualche cosa da sistemare" /
  "Intervento consigliato"), più ora dell'ultimo controllo e pulsante
  "Controlla ora". Disponibile anche come attributo
  `punteggio_salute` del sensore problemi.
- **Card per categoria** (Offline, Batterie, Automazioni, Fantasmi)
  cliccabili per filtrare l'elenco.
- **Filtri per gravità** (Urgenti / Da guardare / Lievi) e **ricerca**
  per nome o entità.
- Problemi come **card leggibili** in sezioni collassabili per tipo
  (fantasmi chiusi di default se tanti), con suggerimento d'azione,
  "da quando" in formato umano e elenco delle entità coinvolte.
- Card Lovelace ridisegnata in stile coerente: punteggio, frase e
  conteggi per categoria; un tocco apre il pannello.
- **Entità fantasma raggruppate** per dispositivo (o prefisso del
  nome): un problema per gruppo invece di decine di righe.
- **Offline segnalati subito**: la durata viene seminata dall'ultimo
  cambio di stato, così chi è offline da giorni compare alla prima
  verifica, senza aspettare la soglia dall'installazione.

### Note

- Nomi entità ripuliti (niente prefisso duplicato). Le installazioni
  esistenti mantengono i loro `entity_id`; reinstallando possono
  cambiare — pannello e card si adattano da soli.
