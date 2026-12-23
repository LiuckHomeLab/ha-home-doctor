<p align="center">
  <img src="custom_components/home_doctor/brand/logo.png" alt="Home Doctor" width="520">
</p>

# Home Doctor

Il dottore della casa: controlla la salute del tuo Home Assistant e segnala
**cosa non sta andando**, prima che tu lo scopra per caso. Luci offline da
giorni, automazioni che non possono più scattare, batterie scariche, entità
fantasma: li raccoglie in un **pannello nella barra laterale** (solo
amministratori) con punteggio salute 0–100, e può avvisarti quando compare
un problema nuovo.

![Pannello Home Doctor](docs/home-doctor-panel.png)

*Screenshot con dati di esempio.*

## Cosa controlla

| Controllo | Descrizione |
|---|---|
| Entità non raggiungibili | Entità `unavailable` da più ore della soglia (predefinito 24 h), raggruppate per dispositivo |
| Sensori sconosciuti | Sensori `unknown` da più ore della soglia |
| Entità fantasma | Entità `restored` rimaste da configurazioni cancellate, raggruppate per dispositivo o prefisso |
| Batterie | Sensori batteria sotto la soglia (predefinito 20%) e batterie in calo rapido, a esaurimento entro circa un mese |
| Automazioni | `unavailable` (non possono scattare), mai scattate, ferme da oltre N giorni (predefinito 90, 0 = disattivo) |
| Riferimenti rotti | Automazioni che citano entità inesistenti o destinatari notifica segnaposto (es. `TUO_TELEFONO`) |
| Integrazioni | In errore o che riprovano da tempo; morte o inutilizzate (disabilitate con entità residue, configurate ma non caricate, caricate con tutte le entità disabilitate) |
| Installato ma non usato | Duplicati evidenti, card frontend mai citate nelle plance lette, add-on senza integrazione attiva, integrazioni Marketplace senza configurazione attiva (gravità bassa: «verifica prima di rimuovere», nessuna rimozione automatica) |
| Aggiornamenti in attesa | Disponibili da oltre N giorni (predefinito 14, 0 = disattivo) |
| Backup | Nessun backup, ultimo più vecchio della soglia (predefinito 3 giorni), nessuna copia fuori dal sistema (es. Google Drive o NAS) o copia esterna non aggiornata, backup automatico non configurato o fallito, retention sotto il minimo, promemoria emergency kit per i backup cifrati |
| Setup guidato | Checklist delle configurazioni incomplete rilevabili dalle config entry (destinatari notify vuoti, backup senza copia esterna, scadenza tariffa mancante, ecc.): solo chiavi note in whitelist, nessun segreto letto, nessuna voce inventata |
| Health check post-aggiornamento | Entità critiche `unavailable` ora, componenti non caricati, riferimenti a entità inesistenti nelle plance leggibili, versioni frontend non allineate (manifest vs costante VERSION vs commento JS vs `?v=` della risorsa) |
| Risorse di sistema | CPU/RAM sopra soglia in modo sostenuto (predefinito 90% per 10 minuti), disco pieno (85% media, 95% alta), temperatura CPU alta (predefinito 80 °C), da System Monitor auto-rilevato o sensori configurabili |

Ogni problema ha gravità (alta/media/bassa), dettaglio in linguaggio
semplice, suggerimento d'azione e da quando è presente.

**Diagnostica guidata**: ogni card spiega in parole semplici cosa
significa il problema, che **impatto** ha, la **possibile causa**
(formulata con prudenza: dai soli stati non è una certezza), i **passi
consigliati** e come **verificare dopo l'azione**. Le azioni proposte
sono solo sicure: aprire la pagina giusta (dispositivo, entità,
automazione, integrazione, Backup, Aggiornamenti…), **Ricontrolla ora**
(con esito in card: risolto o ancora presente) e ignora/ripristina.
L'unica azione che tocca il sistema è la **ricarica di un'integrazione
già in errore di avvio**, proposta solo in quel caso, sempre dopo
conferma esplicita e rivalidata lato server; niente aggiornamenti,
riavvii, spegnimenti o rimozioni automatici. Negli attributi del
sensore ogni problema porta i campi aggiuntivi `guidance`, `actions` e
`verify` (i campi storici restano invariati). Le entità rumorose
si escludono in configurazione; i problemi si possono **ignorare per 30
giorni o per sempre** dal pannello (non contano nel punteggio e non vengono
notificati, con ripristino dalla sezione Ignorati).

## Pannello e card

Il pannello ha schede **Problemi · Setup · Salute · Sistema**: punteggio
salute con anello colorato, frase riassuntiva e storico degli ultimi 30
giorni; card per categoria (Offline, Batterie, Automazioni, Sistema,
Fantasmi) che filtrano l'elenco; filtri per gravità e ricerca; problemi
come card guidate raggruppate per tipo in sezioni collassabili, con
azioni sicure (apri pagina/dispositivo/integrazione, ricontrolla con
esito di verifica, ignora/ripristina). La scheda **Sistema** mostra
gauge CPU/RAM/temperatura/swap, dettagli e grafici reali delle ultime 24
ore dallo storico di Home Assistant; un sensore mancante è dichiarato, mai
un grafico inventato. Su mobile compare il pulsante menu per riaprire la
barra laterale.

![Card Home Doctor](docs/home-doctor-card.png)

Card Lovelace di riepilogo per le plance (toccarla apre il pannello):

```yaml
type: custom:home-doctor-card
# entity: sensor.home_doctor_problemi   # opzionale
# title: Home Doctor                    # opzionale
```

Senza `entity` la card trova da sola il sensore, anche con prefisso
dispositivo. Ha anteprima nel selettore card ed editor visivo.

## Installazione

**Marketplace / HACS** (repository personalizzato):

1. Aggiungi `LiuckHomeLab/ha-home-doctor` come repository personalizzato,
   categoria **Integrazione**, e installa **Home Doctor**.
2. Riavvia Home Assistant.
3. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione →
   Home Doctor**.

**Manuale**: copia `custom_components/home_doctor` in
`config/custom_components/`, riavvia e aggiungi l'integrazione come sopra.

## Configurazione

In **Configura Home Doctor** regoli, tra l'altro:

- ore prima di segnalare un'entità non raggiungibile (predefinito 24),
  anche con soglie separate per tipo di dispositivo (luci, interruttori,
  sensori, clima, tapparelle, serrature, telecamere…; attenzione alle luci
  smart spente da interruttore fisico);
- soglia batteria scarica (predefinito 20%), giorni per automazione ferma
  (90) e aggiornamento in attesa (14), entità da ignorare;
- **notifica dei nuovi problemi** e destinatari `notify.*` (vuoto di
  default): una baseline persistente fa sì che al riavvio vengano notificati
  solo i problemi davvero nuovi, e la prima scansione crea la baseline in
  silenzio;
- **controllo backup** (giorni massimi dall'ultimo, copia fuori dal sistema
  richiesta, retention minima, conferma emergency kit);
- **report settimanale** (giorno e ora) ai destinatari;
- **risorse di sistema**: aggiungi prima l'integrazione integrata **System
  Monitor** e abilita i sensori CPU, memoria, disco («Disk usage (%)») e
  temperatura, oppure scegli tu le quattro entità e le soglie.

Il controllo gira ogni 30 minuti; le transizioni a `unavailable`/`unknown`
sono registrate subito e la durata è seminata dall'ultimo cambio di stato,
così un dispositivo offline da giorni viene segnalato anche alla prima
installazione.

## Entità e servizi

| Entità | Descrizione |
|---|---|
| `sensor.home_doctor_problemi` | Numero di problemi; attributi `problemi`, `conteggi_tipo`, `conteggi_gravita`, `ultimo_controllo`, `punteggio_salute`, `problemi_ignorati`, `storico_punteggio`, `backup` |
| `binary_sensor.home_doctor_problemi_presenti` | On se c'è almeno un problema |
| `sensor.home_doctor_setup_da_completare` | Voci setup da configurare, con `checklist` completa in attributo |
| `sensor.home_doctor_health_check` | Esito health check; attributi `ok`, `sezioni`, `limiti` |
| `binary_sensor.home_doctor_setup_incompleto` / `..._health_check_problemi` | On se restano voci setup medie/alte o problemi health check |
| `button.home_doctor_controllo_ora` / `..._health_check_ora` | Esegue subito un controllo / setup guidato + health check |
| `button.home_doctor_notifica_prova` / `..._report_prova` | Invia subito riepilogo o report settimanale ai destinatari |

Servizi solo amministratori, verificati lato server:
`home_doctor.ignora_problema` (`chiave`, `giorni`; 0 = per sempre),
`home_doctor.ripristina_problema`, `home_doctor.disinstalla_marketplace`
(per i problemi «Installato ma non usato» ancora presenti),
`home_doctor.ricarica_integrazione` (solo integrazioni in errore di
avvio segnalate dalla diagnostica guidata, rivalidata lato server) e i
servizi con
risposta `home_doctor.setup_checklist` / `home_doctor.health_check`. La
diagnostica dell'integrazione include checklist, health check e backup,
senza segreti.

## Limiti

- Home Assistant non espone se l'emergency kit dei backup cifrati è stato
  scaricato: Home Doctor lo ricorda finché non confermi in configurazione
  di averlo scaricato e conservato fuori dal sistema. Allo stesso modo, una
  posizione di rete conta come copia fuori dal sistema ma non se ne conosce
  la posizione fisica; retention o stato non leggibili sono dichiarati non
  verificabili, mai stimati.
- I riferimenti rotti leggono `automations.yaml`: coprono le automazioni da
  interfaccia o in quel file, non quelle in package o altri file YAML.
- Il calo rapido batteria richiede almeno una settimana di storico raccolto
  dall'integrazione: nelle prime settimane il controllo è silenzioso.
- Le entità fantasma vanno rimosse a mano da Impostazioni → Dispositivi e
  servizi → Entità: Home Doctor le segnala, non le cancella.
- Le plance YAML non lette possono contenere card segnalate come
  inutilizzate; `card-mod` non è segnalabile perché agisce via CSS.
- Progetto non ufficiale, non affiliato a Home Assistant.
