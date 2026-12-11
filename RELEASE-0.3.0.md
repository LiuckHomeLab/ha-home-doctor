## Home Doctor 0.3.0 — tutto il giro di migliorie

### Nuovi controlli

- **Riferimenti rotti nelle automazioni**: automazioni che citano
  entità inesistenti o destinatari notifica segnaposto
  (es. `notify.mobile_app_TUO_TELEFONO`), gravità alta. Legge
  `automations.yaml` (automazioni da interfaccia/YAML standard;
  quelle in package sono escluse).
- **Integrazioni in errore**: integrazioni che non si caricano o
  riprovano da tempo senza riuscirci.
- **Aggiornamenti in attesa** da oltre N giorni (predefinito 14,
  configurabile, 0 disattiva).
- **Batterie in calo rapido**: sopra soglia ma in calo tale da
  esaurirsi entro circa un mese, con stima dei giorni restanti
  (richiede almeno una settimana di storico raccolto).

### Pannello

- **Ignora/posticipa un problema** dalla card (30 giorni o per
  sempre), sezione "Ignorati" con ripristino; gli ignorati non
  contano nel punteggio e non vengono notificati. Servizi
  `home_doctor.ignora_problema` / `home_doctor.ripristina_problema`.
- **Azioni rapide**: apri entità, apri automazione, disattiva
  automazione con conferma.
- **Storico punteggio salute** (mini grafico ultimi 30 giorni).
- Nuova categoria **Sistema** (integrazioni in errore, aggiornamenti).

### Segnalazioni e soglie

- **Report settimanale** opzionale (giorno/ora configurabili) con
  punteggio, conteggi e problemi principali; pulsante "Report di
  prova".
- **Soglie offline per tipo di dispositivo** (luci, sensori, TV,
  clima, serrature, telecamere…): 0 = soglia generale.
