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
| Entità fantasma | Entità `restored` rimaste da configurazioni cancellate |
| Batterie scariche | Sensori batteria sotto la soglia (predefinito 20%) |
| Automazioni non disponibili | Automazioni `unavailable`, che non possono scattare |
| Automazioni mai scattate | Automazioni senza mai un trigger (escluse quelle recenti) |
| Automazioni ferme | Automazioni non scattate da oltre N giorni (predefinito 90, 0 = disattivo) |

Ogni problema ha gravità (alta/media/bassa), dettaglio e da quando è
presente. Le entità rumorose si possono escludere in configurazione.

## Entità create

| Entità | Descrizione |
|---|---|
| `sensor.home_doctor_problemi` | Numero di problemi; attributi `problemi` (elenco completo), `conteggi_tipo`, `conteggi_gravita`, `ultimo_controllo` |
| `binary_sensor.home_doctor_problemi_presenti` | On se c'è almeno un problema |
| `button.home_doctor_controllo_ora` | Esegue subito un controllo |
| `button.home_doctor_notifica_prova` | Invia il riepilogo ai destinatari configurati |

## Pannello nella barra laterale

L'integrazione registra da sola la voce **Home Doctor** nella barra
laterale (icona stetoscopio): la pagina mostra il riepilogo e tutti i
problemi raggruppati per tipo, con gravità, entità, dettaglio e da
quando sono presenti. Nessuna configurazione richiesta.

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

Il controllo gira ogni 30 minuti; le transizioni a
`unavailable`/`unknown` vengono registrate subito, così la durata è
misurata dal momento reale del guasto e sopravvive ai riavvii.

## Limitazioni

- Il controllo "automazioni con riferimenti rotti" (entità inesistenti
  nelle azioni) non è ancora incluso: è previsto in una versione
  successiva.
- Le entità fantasma vanno rimosse a mano dall'interfaccia
  (Impostazioni → Dispositivi e servizi → Entità): Home Doctor le
  segnala ma non le cancella.
- Nelle nuove installazioni i nomi delle entità possono avere il
  prefisso del dispositivo; pannello e card trovano il sensore da soli.
- Progetto non ufficiale, non affiliato a Home Assistant.
