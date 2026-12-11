# Home Doctor — integrazione Home Assistant

Il dottore della casa: controlla la salute del tuo Home Assistant e
segnala **cosa non sta andando**, prima che tu lo scopra per caso.

Luci offline da giorni, automazioni che non possono più scattare,
batterie scariche, entità fantasma rimaste da vecchie configurazioni:
Home Doctor li raccoglie in un **pannello dedicato nella barra
laterale**, creato automaticamente dall'integrazione, e può avvisarti
quando compare un problema nuovo.

## Cosa controlla

| Controllo | Descrizione |
|---|---|
| Entità non raggiungibili | Entità `unavailable` da più ore della soglia (predefinito 24 h), raggruppate per dispositivo |
| Sensori sconosciuti | Sensori `unknown` da più ore della soglia |
| Entità fantasma | Entità `restored` rimaste da configurazioni cancellate, raggruppate per dispositivo o prefisso del nome |
| Batterie scariche | Sensori batteria sotto la soglia (predefinito 20%) |
| Automazioni non disponibili | Automazioni `unavailable`, che non possono scattare |
| Automazioni mai scattate | Automazioni senza mai un trigger (escluse quelle recenti) |
| Automazioni ferme | Automazioni non scattate da oltre N giorni (predefinito 90, 0 = disattivo) |
| Riferimenti rotti | Automazioni che citano entità inesistenti o destinatari notifica segnaposto (es. `TUO_TELEFONO`) |
| Integrazioni in errore | Integrazioni che non si caricano o riprovano da tempo |
| Integrazioni morte o inutilizzate | Integrazioni disabilitate con entità residue, configurate ma non caricate senza entità attive, o caricate con tutte le entità disabilitate (disattivabile in configurazione) |
| Installato ma non usato (Marketplace) | Duplicati evidenti, card frontend mai citate nelle dashboard lette, add-on senza integrazione attiva e integrazioni Marketplace senza configurazione attiva (disattivabile in configurazione) |
| Aggiornamenti in attesa | Aggiornamenti disponibili da oltre N giorni (predefinito 14, 0 = disattivo) |
| Batterie in calo rapido | Batterie sopra soglia ma in calo tale da esaurirsi entro circa un mese |

Ogni problema ha gravità (alta/media/bassa), dettaglio e da quando è
presente. Le entità rumorose si possono escludere in configurazione.

Il controllo delle integrazioni inutilizzate esclude i domini core/di
sistema senza entità per design (backup, analytics, marketplace,
Supervisor, recorder, frontend e simili) e non duplica le integrazioni
già segnalate in errore. Un'integrazione caricata senza entità (es.
strumenti frontend o di servizio) non viene segnalata.

Il controllo Marketplace è volutamente prudente (gravità bassa,
"verifica prima di rimuovere"): segnala solo duplicati evidenti
(stesso nome, o alias noti come Bill Tracker/Billy), card frontend
note non trovate nelle dashboard che è stato possibile leggere,
add-on con dipendenza certa non attiva (es. Mosquitto senza MQTT,
MariaDB se il recorder non la usa) e integrazioni Marketplace note
senza configurazione attiva. Limiti: le dashboard YAML non lette
possono contenere card segnalate come inutilizzate; `card-mod` non è
segnalabile perché agisce via CSS; pacchetti sconosciuti alla mappa
nome→dominio/tag non vengono segnalati. Nessuna rimozione automatica.

## Entità create

| Entità | Descrizione |
|---|---|
| `sensor.home_doctor_problemi` | Numero di problemi; attributi `problemi` (elenco completo), `conteggi_tipo`, `conteggi_gravita`, `ultimo_controllo`, `punteggio_salute` (0-100) |
| `binary_sensor.home_doctor_problemi_presenti` | On se c'è almeno un problema |
| `button.home_doctor_controllo_ora` | Esegue subito un controllo |
| `button.home_doctor_notifica_prova` | Invia il riepilogo ai destinatari configurati |
| `button.home_doctor_report_prova` | Invia subito il report settimanale |

Attributi aggiuntivi del sensore: `problemi_ignorati` (problemi
posticipati/ignorati dal pannello) e `storico_punteggio` (punteggio
salute giornaliero, ultimi 90 giorni).

Servizi: `home_doctor.ignora_problema` (`chiave`, `giorni`; 0 = per
sempre) e `home_doctor.ripristina_problema` (`chiave`), usati dai
pulsanti del pannello ma richiamabili anche da automazioni.

## Pannello nella barra laterale

L'integrazione registra da sola la voce **Home Doctor** nella barra
laterale (icona stetoscopio). La pagina è pensata per essere letta a
colpo d'occhio:

- **Punteggio salute casa** 0-100 con anello colorato e frase
  riassuntiva ("La casa sta bene", "Qualche cosa da sistemare",
  "Intervento consigliato"). Il punteggio penalizza i problemi per
  gravità (urgenti -10, da guardare -4, lievi -1, con un tetto per
  fascia così tanti problemi lievi non lo azzerano da soli).
- **Storico del punteggio** degli ultimi 30 giorni in un mini grafico.
- **Card per categoria** (Offline, Batterie, Automazioni, Fantasmi, Sistema)
  con conteggio: toccandone una si filtra l'elenco, toccandola di
  nuovo si torna a vedere tutto.
- **Filtri per gravità** e **ricerca** per nome o entità.
- Problemi come **card leggibili** raggruppate per tipo in sezioni
  collassabili (i fantasmi partono chiusi se sono tanti), ognuna con
  dettaglio in linguaggio semplice, suggerimento d'azione, da quando
  è presente e le entità coinvolte.
- **Azioni sulle card**: apri l'entità, apri/disattiva l'automazione,
  **ignora il problema per 30 giorni o per sempre** (sezione
  "Ignorati" in fondo, con ripristino). I problemi ignorati non
  contano nel punteggio e non vengono notificati.

Nessuna configurazione richiesta; il pulsante "Controlla ora" avvia
subito una nuova verifica. Su mobile (modalità narrow) in alto a
sinistra compare il pulsante menu per riaprire la barra laterale e
cambiare schermata.

È inclusa anche una card Lovelace di riepilogo:

```yaml
type: custom:home-doctor-card
# entity: sensor.home_doctor_problemi   # opzionale
# title: Home Doctor                    # opzionale
```

Senza `entity` la card usa il nome predefinito e, se assente, trova da
sola il sensore anche con prefisso dispositivo. Toccarla apre il
pannello.

## Installazione

### Marketplace (repository personalizzato)

Su Home Assistant 2026.11 o successivo (HACS è diventato Marketplace):

1. Impostazioni → **Marketplace** → **Aggiungi da link** → inserisci
   `LiuckHomeLab/ha-home-doctor` e conferma (serve collegare GitHub).
2. Installa **Home Doctor** e riavvia Home Assistant.

Su versioni precedenti, con HACS: menu ⋮ → **Repository
personalizzati** → aggiungi l'URL di questo repository, categoria
**Integrazione**.

### Manuale

1. Copia la cartella `custom_components/home_doctor` nella cartella
   `custom_components` della tua configurazione Home Assistant.
2. Riavvia Home Assistant.

## Configurazione

Impostazioni → Dispositivi e servizi → **Aggiungi integrazione** →
**Home Doctor**:

- **Ore prima di segnalare un'entità non raggiungibile** (predefinito 24)
- **Soglia batteria scarica** (predefinito 20%)
- **Giorni prima di segnalare un'automazione ferma** (predefinito 90,
  0 disattiva il controllo sulle automazioni ferme/mai scattate)
- **Entità da ignorare**: escludi ciò che sai essere normale
  (TV spenta, tosaerba in letargo invernale…)
- **Notifica i nuovi problemi** e **destinatari**: una o più entità
  `notify.*`. La notifica parte solo per problemi nuovi; se un
  problema si risolve e ricompare, viene rinotificato.
- **Giorni prima di segnalare un aggiornamento in attesa**
  (predefinito 14, 0 disattiva).
- **Report settimanale**: giorno e ora di una notifica di riepilogo
  (punteggio, conteggi, problemi principali) ai destinatari.
- **Soglie offline per tipo di dispositivo** (luci, interruttori,
  sensori, sensori binari, lettori multimediali, clima, tapparelle,
  serrature, telecamere): ore prima della segnalazione per ciascun
  tipo; 0 usa la soglia generale. Attenzione alle luci smart spente
  da interruttore fisico: risultano offline, una soglia troppo bassa
  genera falsi allarmi.

Il controllo gira ogni 30 minuti; le transizioni a
`unavailable`/`unknown` vengono registrate subito e la durata viene
seminata dall'ultimo cambio di stato (`last_changed`), così un
dispositivo offline da giorni viene segnalato immediatamente anche
alla prima installazione. Nota: se Home Assistant si riavvia mentre
un'entità è già offline, `last_changed` riparte dal riavvio, ma da
quel momento la durata registrata da Home Doctor sopravvive ai
riavvii successivi.

> **Aggiornamento alla 0.2.0**: i nomi delle entità sono stati
> ripuliti (niente più prefisso duplicato tipo
> `sensor.home_doctor_home_doctor_problemi`). Le installazioni
> esistenti mantengono i loro `entity_id`; in caso di reinstallazione
> gli `entity_id` possono cambiare (pannello e card trovano il
> sensore da soli, automazioni e dashboard personali vanno
> eventualmente aggiornate).

## Limitazioni

- Il controllo dei riferimenti rotti legge `automations.yaml`:
  copre le automazioni create da interfaccia o in quel file, **non**
  quelle definite in package o in altri file YAML. I destinatari
  notifica vengono segnalati solo se sono segnaposto evidenti
  (es. `TUO_TELEFONO`): i servizi `notify.*` legacy senza entità non
  sono verificabili con certezza. Per evitare falsi positivi, nei
  template vengono riconosciuti solo domini entità Home Assistant
  noti e vengono ignorate variabili come `today`, `trigger`, `this`,
  `repeat` e quelle definite con `variables`/`response_variable`;
  anche hash/UUID delle condizioni dispositivo non sono trattati
  come `entity_id`.
- Il calo batteria richiede almeno una settimana di storico raccolto
  dall'integrazione (un campione al giorno): nelle prime settimane
  dopo l'installazione questo controllo è silenzioso.
- Le entità fantasma vanno rimosse a mano dall'interfaccia
  (Impostazioni → Dispositivi e servizi → Entità): Home Doctor le
  segnala ma non le cancella.
- Nelle nuove installazioni i nomi delle entità possono avere il
  prefisso del dispositivo; pannello e card trovano il sensore da soli
  (per nome, suffisso o attributi).
- Progetto non ufficiale, non affiliato a Home Assistant.
