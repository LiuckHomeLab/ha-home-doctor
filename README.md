# Home Doctor — integrazione Home Assistant

![Home Doctor](custom_components/home_doctor/brand/logo.png)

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
| Backup | Nessun backup, ultimo backup più vecchio della soglia (predefinito 3 giorni), nessuna copia fuori dal sistema (es. Google Drive o NAS) o copia esterna non aggiornata, backup automatico non configurato o fallito, retention sotto il minimo configurato (se rilevabile) e promemoria emergency kit per i backup cifrati |
| Setup guidato | Checklist delle configurazioni incomplete rilevabili dalle config entry delle integrazioni (disattivabile): servizio/destinatari notify vuoti, allarme sensore offline Appliance Monitor spento, backup automatico non attivo o senza copia fuori dal sistema, scadenza tariffa Indici Energia mancante o passata, portata zone Giardino mancante, prezzo €/kWh mancante. Solo chiavi note in whitelist: nessun segreto letto, nessuna voce inventata. Le voci lievi restano nella checklist; quelle medie/alte diventano un problema aggregato per integrazione |
| Health check post-aggiornamento | Entità critiche `unavailable` ora (allarme, serrature, clima, telecamere, automazioni), componenti/config entry non caricati, riferimenti a entità inesistenti nelle dashboard Lovelace leggibili e versioni frontend non allineate (manifest vs costante VERSION/FRONTEND_VERSION vs commento versione JS vs `?v=` della risorsa Lovelace). Ciò che non è leggibile è dichiarato nei limiti |
| Risorse di sistema | CPU/RAM sopra soglia in modo sostenuto (predefinito 90% per 10 minuti), disco pieno (85% media, 95% alta), temperatura CPU alta (predefinito 80 °C). Sensori auto-rilevati dall'integrazione integrata System Monitor o configurabili; disattivabile in configurazione |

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
nome→dominio/tag non vengono segnalati. Nessuna rimozione automatica:
la rimozione è sempre una scelta esplicita dal pannello (vedi sotto).

## Entità create

| Entità | Descrizione |
|---|---|
| `sensor.home_doctor_problemi` | Numero di problemi; attributi `problemi` (elenco completo), `conteggi_tipo`, `conteggi_gravita`, `ultimo_controllo`, `punteggio_salute` (0-100) |
| `binary_sensor.home_doctor_problemi_presenti` | On se c'è almeno un problema |
| `button.home_doctor_controllo_ora` | Esegue subito un controllo |
| `button.home_doctor_notifica_prova` | Invia il riepilogo ai destinatari configurati |
| `button.home_doctor_report_prova` | Invia subito il report settimanale |
| `sensor.home_doctor_setup_da_completare` | Voci setup da configurare; attributo `checklist` completo (stato ok/da configurare/non verificabile, azione suggerita) |
| `sensor.home_doctor_health_check` | Problemi health check; attributi `ok`, `sezioni`, `limiti` |
| `binary_sensor.home_doctor_setup_incompleto` | On se restano voci setup medie/alte |
| `binary_sensor.home_doctor_health_check_problemi` | On se l'health check trova problemi |
| `button.home_doctor_health_check_ora` | Riesegue subito setup guidato + health check |

Attributi aggiuntivi del sensore: `problemi_ignorati` (problemi
posticipati/ignorati dal pannello), `storico_punteggio` (punteggio
salute giornaliero, ultimi 90 giorni) e `backup` (diagnostica:
età ultimo backup, posizioni, retention se rilevabile, prossimo
automatico e limiti di verificabilità).

Servizi (solo amministratori, verificati lato server):
`home_doctor.ignora_problema` (`chiave`, `giorni`; 0 = per
sempre), `home_doctor.ripristina_problema` (`chiave`) e
`home_doctor.disinstalla_marketplace` (`chiave`:
disinstalla dal Marketplace il pacchetto di un problema "Installato
ma non usato" ancora presente), usati dai pulsanti del pannello. Servizi con risposta: `home_doctor.setup_checklist` e `home_doctor.health_check` rieseguono il controllo e restituiscono checklist/esito. La diagnostica dell'integrazione (Scarica diagnostica) include checklist setup, health check e backup, senza segreti.

## Pannello nella barra laterale

L'integrazione registra da sola la voce **Home Doctor** nella barra
laterale (icona stetoscopio), **visibile solo agli amministratori**
(`require_admin`, guardia nel pannello e servizi protetti lato
server). La pagina è pensata per essere letta a colpo d'occhio, con
schede **Problemi · Setup · Salute · Sistema**:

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
- **Setup guidato** (scheda Setup): checklist come card con
  chip stato scritti per esteso (OK / Da configurare / Non
  verificabile), dettaglio e dove andare a sistemare ogni voce;
  conteggio "N da configurare" nell'intestazione e in testata.
- **Health check post-aggiornamento** (scheda Salute): card per entità
  critiche non disponibili, componenti non caricati, riferimenti rotti
  nelle dashboard e versioni frontend/card non allineate, con limiti
  dichiarati; se è tutto a posto una sola riga lo dice. A controllo
  disattivato o non ancora eseguito la sezione non compare (niente
  falso "Tutto ok").

- **Sistema** (scheda Sistema): gauge CPU/RAM/Temp. CPU/Swap con le
  soglie della vecchia plancia Sistema (70/90, 65/80, 50/80) e stato
  scritto, dettagli RAM/disco/carico/ultimo avvio e grafici reali
  delle ultime 24 ore da storico Home Assistant. Sensori System
  Monitor auto-rilevati (nomi EN/IT) o configurati nelle opzioni;
  sensore mancante dichiarato, mai grafico inventato. La vecchia
  plancia Sistema può quindi essere eliminata.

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
pannello. Compare nel selettore card con anteprima e ha un editor
visivo per titolo ed entity opzionale.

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
  `notify.*` (vuoto di default). Home Doctor mantiene una
  **baseline persistente** dei problemi già noti: al riavvio
  notifica solo i problemi davvero nuovi rispetto alla baseline
  salvata, i problemi risolti escono dalla baseline (se
  ricompaiono vengono rinotificati) e la prima scansione in
  assoluto crea la baseline senza notifiche. Baseline e notifiche
  vengono aggiornate solo su scansioni a Home Assistant
  completamente avviato, così l'elenco parziale dello startup non
  genera spam; se l'invio di una notifica fallisce, i problemi
  nuovi restano fuori dalla baseline e vengono riprovati alla
  scansione successiva.
- **Giorni prima di segnalare un aggiornamento in attesa**
  (predefinito 14, 0 disattiva).
- **Controllo backup** (predefinito attivo): giorni massimi
  dall'ultimo backup (predefinito 3, 0 disattiva il controllo
  età), copia fuori dal sistema richiesta (predefinito sì: una
  posizione diversa da quella locale, es. Google Drive o NAS),
  copie minime di retention (predefinito 0 = retention solo
  riportata in diagnostica) e conferma emergency kit (vedi
  Limitazioni).
- **Report settimanale**: giorno e ora di una notifica di riepilogo
  (punteggio, conteggi, problemi principali) ai destinatari.
- **Risorse di sistema** (predefinito attivo): per usarlo aggiungi
  prima l'integrazione integrata **System Monitor**
  (Impostazioni → Dispositivi e servizi → Aggiungi integrazione →
  System Monitor) e abilita i sensori CPU, memoria, disco e
  temperatura (sono disabilitati di default; per il disco serve
  «Disk usage (%)», non i GiB usati/liberi). Home Doctor li
  auto-rileva (`sensor.processor_use`,
  `sensor.memory_use_percent`, `sensor.disk_use_percent`,
  `sensor.processor_temperature` e varianti con prefisso, inclusi i
  nomi nuovi senza suffisso `_percent`); in
  alternativa scegli tu le quattro entità in **Configura Home
  Doctor**, dove regoli anche le soglie: CPU e RAM (predefinito
  90%) segnalano solo se restano sopra soglia per i minuti
  configurati (predefinito 10, così i picchi brevi non disturbano),
  disco a 85% (media) e 95% (alta), temperatura CPU a 80 °C.
  Senza sensori di sistema il controllo resta silenzioso e il
  pannello mostra solo una nota informativa.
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

- **Emergency kit**: Home Assistant non espone via API se
  l'emergency kit dei backup cifrati è stato scaricato. Home
  Doctor lo segnala come promemoria lieve finché non confermi in
  **Configura Home Doctor** di averlo scaricato e di conservarlo
  fuori dal sistema; non può verificarlo davvero. Allo stesso
  modo, una posizione di rete (NAS) conta come copia fuori dal
  sistema, ma Home Doctor non sa dove si trova fisicamente. Se
  retention o stato backup non sono leggibili dall'API, vengono
  dichiarati come non verificabili invece di essere stimati. Se una
  singola posizione (es. Google Drive) non è leggibile in una
  scansione, la copia esterna risulta "non verificabile" (gravità
  bassa), non "solo locale" o "nessun backup" come fatto accertato.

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


## English summary

Home Doctor watches your Home Assistant health and lists problems
(unreachable entities, low batteries, stale automations, ghost
entities, dead/unused integrations, installed-but-unused Marketplace
items) in a sidebar panel, with optional notifications for new
problems and a weekly report.

**Persistent baseline (v0.8.0):** notifications fire only for
problems that are genuinely new compared with the saved baseline;
resolved problems leave the baseline and the very first scan
creates it silently. **Backup check (v0.8.0):** last-backup age
(default 3 days), a copy outside the system (e.g. Google Drive or
NAS), automatic-backup failures, retention when readable, and an
emergency-kit reminder for encrypted backups — Home Assistant does
not expose whether the kit was downloaded, so you confirm it in the
options.

**System resources (v0.6.0):** add the built-in **System Monitor**
integration and enable its CPU, memory, disk and temperature
sensors (disabled by default; for disk enable "Disk usage (%)",
not the GiB used/free sensors). Home Doctor auto-detects them
(`sensor.processor_use`, `sensor.memory_use_percent`,
`sensor.disk_use_percent`, `sensor.processor_temperature`, plus
prefixed/localized variants and newer names without the `_percent`
suffix), or you can pick the four entities
yourself under **Configure Home Doctor**, where you also set the
thresholds: CPU and RAM (default 90%) are flagged only when they
stay above threshold for the configured minutes (default 10, so
brief spikes are ignored), disk at 85% (medium) and 95% (high),
CPU temperature at 80 °C. The check can be disabled; with no
system sensors present it stays silent and the panel only shows an
informational note.

**Guided setup & post-update health check (v0.9.0):** a checklist of incomplete configuration detectable from config entries (empty notify service/targets, Appliance Monitor offline alarm off, automatic backup inactive or no off-system copy, missing/expired Indici Energia tariff expiry, missing Giardino zone flow rate), exposed as `sensor.home_doctor_setup_da_completare` with the full checklist in attributes, plus a post-update health check (critical entities unavailable now, components not loaded, broken dashboard entity references, misaligned frontend/card versions across manifest, version constant, JS header and Lovelace resource `?v=`) as `sensor.home_doctor_health_check`. Response services `home_doctor.setup_checklist` / `home_doctor.health_check` and config-entry diagnostics included; unreadable data is declared as a limit, never invented. Also includes the v0.8.1 broken-reference false-positive fixes. **Panel sections (v0.9.1):** the guided-setup checklist and the post-update health check are shown in the sidebar panel below the problem list (status chips spelled out, where to fix each item, declared limits, no false "all ok" when the check is disabled or has not run yet), with Setup/Health counts in the header; v0.9.1 also implements the setup/health entities referenced but not defined in v0.9.0.
