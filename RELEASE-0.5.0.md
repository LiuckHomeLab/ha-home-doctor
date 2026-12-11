## Home Doctor 0.5.0 — installato ma non usato (Marketplace)

### Novità

- **Nuovo controllo: installato ma non usato** (categoria Sistema,
  gravità bassa, disattivabile in configurazione). Segnala, sempre
  con suggerimento prudente "verifica prima di rimuovere":
  - **duplicati evidenti**: stesso nome installato due volte o alias
    noti della stessa cosa (es. Bill Tracker e Billy, due
    integrazioni Midea LAN);
  - **card frontend** installate ma mai citate nelle dashboard che è
    stato possibile leggere;
  - **add-on** con dipendenza certa non attiva (es. Mosquitto senza
    integrazione MQTT, MariaDB se il recorder non la usa) e add-on
    strumento di prova/diagnostica;
  - **integrazioni Marketplace** note senza nessuna configurazione
    attiva.

### Limiti noti

- Le dashboard YAML non lette possono contenere card segnalate come
  inutilizzate: il dettaglio lo dichiara ("non trovata nelle
  dashboard lette").
- `card-mod` non è segnalabile (agisce via CSS, non compare come tag
  nelle dashboard).
- Pacchetti sconosciuti alla mappa nome→dominio/tag non vengono
  segnalati: meglio un falso negativo che un falso positivo.
- Nessuna rimozione automatica: decide sempre l'utente.
