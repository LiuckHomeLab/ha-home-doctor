// Home Doctor Panel v0.11.0 — pannello sidebar incluso nell'integrazione.
// Punteggio salute casa con storico, card per categoria cliccabili,
// filtri per gravità, ricerca, problemi come card raggruppate per tipo,
// azioni rapide (apri entità/automazione, disattiva), problemi ignorati.
// Diagnostica guidata: ogni card spiega in parole semplici cosa
// significa il problema, impatto, possibile causa prudente, passi
// consigliati e verifica dopo l'azione; azioni solo sicure dal
// backend (guidance/actions/verify), ricarica integrazione solo se
// proposta dal backend e dopo conferma, ricontrollo con esito.
// Schede Problemi/Setup/Salute/Sistema: Sistema assorbe la vecchia
// plancia (gauge, dettagli, grafici 24h reali da storico HA).
// Pannello solo admin (require_admin + guardia frontend + servizi).
// Legge i problemi dal sensore dell'integrazione (attributi "problemi",
// "problemi_ignorati", "storico_punteggio", "setup_checklist",
// "health_check"), trovato per nome predefinito, suffisso o attributi;
// si aggiorna a ogni cambio senza perdere filtri, ricerca o sezioni
// aperte/chiuse.

// Logo Habix v4 (cuore + battito) inline: niente richieste extra, nitido a ogni zoom.
const HD_LOGO_SVG = `<svg width="40" height="40" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><defs><linearGradient id="hd-logo-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0091c9"/><stop offset="1" stop-color="#673ab7"/></linearGradient></defs><path d="M32 56C15 43 9 33 9 22 9 13.5 15 7 22 7c4.5 0 8 2.5 10 6 2-3.5 5.5-6 10-6 7 0 13 6.5 13 15 0 11-6 21-23 34Z" fill="none" stroke="url(#hd-logo-grad)" stroke-width="6" stroke-linejoin="round"/><path d="M13 31h10l4.5-10L34 42l4-11h13" fill="none" stroke="#f5b301" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

const CATEGORIE = [
  {
    id: "offline",
    label: "Offline",
    icon: "mdi:wifi-off",
    color: "#F87171",
    tipi: ["unavailable", "unknown"],
  },
  {
    id: "batterie",
    label: "Batterie",
    icon: "mdi:battery-alert-variant-outline",
    color: "#FBBF24",
    tipi: ["battery_low", "battery_draining"],
  },
  {
    id: "automazioni",
    label: "Automazioni",
    icon: "mdi:robot-off-outline",
    color: "#6FA8BB",
    tipi: [
      "automation_unavailable",
      "broken_reference",
      "automation_never_run",
      "automation_stale",
    ],
  },
  {
    id: "sistema",
    label: "Sistema",
    icon: "mdi:cog-outline",
    color: "#6FA8BB",
    tipi: ["setup_incompleto", "health_check", "backup", "system_resource", "integration_error", "integration_unused", "marketplace_unused", "update_pending"],
  },
  {
    id: "fantasmi",
    label: "Fantasmi",
    icon: "mdi:ghost-outline",
    color: "#7D838A",
    tipi: ["ghost"],
  },
];

const TIPI = {
  unavailable: {
    label: "Dispositivi non raggiungibili",
    icon: "mdi:wifi-off",
    suggerimento:
      "Controlla alimentazione e connessione; se è spento di proposito, escludilo dalle opzioni di Home Doctor.",
  },
  unknown: {
    label: "Sensori in stato sconosciuto",
    icon: "mdi:help-circle-outline",
    suggerimento:
      "Il sensore non sta riportando valori: verifica il dispositivo o la sua integrazione.",
  },
  battery_low: {
    label: "Batterie scariche",
    icon: "mdi:battery-alert-variant-outline",
    suggerimento: "Sostituisci o ricarica la batteria prima che il dispositivo si spenga.",
  },
  battery_draining: {
    label: "Batterie in calo rapido",
    icon: "mdi:battery-minus-outline",
    suggerimento:
      "La carica sta scendendo più in fretta del solito: tieni d'occhio il dispositivo e prepara una batteria di ricambio.",
  },
  automation_unavailable: {
    label: "Automazioni non disponibili",
    icon: "mdi:robot-off-outline",
    suggerimento:
      "L'automazione non può scattare: ricaricala da Impostazioni → Automazioni o controlla gli errori nei registri.",
  },
  broken_reference: {
    label: "Riferimenti rotti nelle automazioni",
    icon: "mdi:link-variant-off",
    suggerimento:
      "L'automazione punta a entità che non esistono più: aprila e correggi o rimuovi i riferimenti rotti.",
  },
  automation_never_run: {
    label: "Automazioni mai scattate",
    icon: "mdi:robot-outline",
    suggerimento:
      "Verifica trigger e condizioni: forse non si verificano mai, o l'automazione non serve più.",
  },
  automation_stale: {
    label: "Automazioni ferme da tempo",
    icon: "mdi:robot-confused-outline",
    suggerimento:
      "Se è stagionale (es. irrigazione in inverno) puoi escluderla; altrimenti controlla perché non scatta più.",
  },
  backup: {
    label: "Backup",
    icon: "mdi:backup-restore",
    suggerimento:
      "Controlla Impostazioni → Sistema → Backup: backup automatico attivo, una copia anche fuori dal sistema (es. Google Drive) ed emergency kit scaricato e conservato altrove. Soglie e conferma emergency kit in Configura Home Doctor.",
  },
  system_resource: {
    label: "Risorse di sistema",
    icon: "mdi:memory",
    suggerimento:
      "CPU, RAM, disco o temperatura oltre soglia: controlla cosa sta consumando risorse o libera spazio sul disco. Le soglie si cambiano in Configura Home Doctor.",
  },
  integration_error: {
    label: "Integrazioni in errore",
    icon: "mdi:alert-decagram-outline",
    suggerimento:
      "L'integrazione non si è caricata correttamente: controlla i registri e prova a ricaricarla da Impostazioni → Dispositivi e servizi.",
  },
  integration_unused: {
    label: "Integrazioni morte o inutilizzate",
    icon: "mdi:puzzle-remove-outline",
    suggerimento:
      "Rimuovila da Impostazioni → Dispositivi e servizi se non la usi più: libererai anche le sue entità residue.",
  },
  marketplace_unused: {
    label: "Installato ma non usato (Marketplace)",
    icon: "mdi:package-variant-remove",
    suggerimento:
      "Sembra installato ma non usato (duplicato, card mai citata nelle dashboard lette o add-on senza integrazione attiva): verifica prima di rimuovere dal Marketplace.",
  },
  update_pending: {
    label: "Aggiornamenti in attesa",
    icon: "mdi:update",
    suggerimento:
      "C'è un aggiornamento pronto: installalo quando hai un momento, leggendo prima le note di rilascio.",
  },
  setup_incompleto: {
    label: "Configurazione incompleta (setup guidato)",
    icon: "mdi:clipboard-alert-outline",
    suggerimento:
      "Vedi la scheda Setup: ogni voce dice cosa manca e dove andare a configurarla.",
  },
  health_check: {
    label: "Health check post-aggiornamento",
    icon: "mdi:heart-pulse",
    suggerimento:
      "Vedi la scheda Salute per il dettaglio (entità critiche, dashboard, versioni card).",
  },
  ghost: {
    label: "Entità fantasma",
    icon: "mdi:ghost-outline",
    suggerimento:
      "Rimuovile da Impostazioni → Dispositivi e servizi → Entità: sono resti di configurazioni cancellate.",
  },
};

const ORDINE_TIPI = Object.keys(TIPI);
const GRAVITA = {
  alta: { label: "Alta", color: "#F87171" },
  media: { label: "Media", color: "#FBBF24" },
  bassa: { label: "Bassa", color: "#7D838A" },
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function punteggioSalute(problemi) {
  // Alta -10 (max -40), media -4 (max -24), bassa -1 (max -16).
  const c = { alta: 0, media: 0, bassa: 0 };
  for (const p of problemi) if (p.gravita in c) c[p.gravita] += 1;
  const penalita =
    Math.min(c.alta * 10, 40) +
    Math.min(c.media * 4, 24) +
    Math.min(c.bassa * 1, 16);
  return Math.max(0, 100 - penalita);
}

function fraseSalute(punteggio, totale) {
  if (totale === 0) return "La casa sta bene";
  if (punteggio >= 90) return "La casa sta bene";
  if (punteggio >= 60) return "Qualche cosa da sistemare";
  return "Intervento consigliato";
}

function coloreSalute(punteggio) {
  if (punteggio >= 90) return "#34D399";
  if (punteggio >= 60) return "#FBBF24";
  return "#F87171";
}

function daQuando(iso) {
  if (!iso) return "";
  const diff = Date.now() - new Date(iso).getTime();
  if (Number.isNaN(diff) || diff < 0) return "";
  const minuti = Math.floor(diff / 60000);
  if (minuti < 2) return "da poco";
  if (minuti < 60) return `da ${minuti} minuti`;
  const ore = Math.floor(minuti / 60);
  if (ore < 24) return ore === 1 ? "da 1 ora" : `da ${ore} ore`;
  const giorni = Math.floor(ore / 24);
  if (giorni === 1) return "da ieri";
  if (giorni < 14) return `da ${giorni} giorni`;
  if (giorni < 60) return `da ${Math.round(giorni / 7)} settimane`;
  return `da ${Math.round(giorni / 30)} mesi`;
}

function dataBreve(iso) {
  // Accetta "YYYY-MM-DD" (storico) o timestamp ISO completo.
  const d = /^\d{4}-\d{2}-\d{2}$/.test(String(iso))
    ? new Date(`${iso}T12:00:00`)
    : new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("it-IT", { day: "numeric", month: "short" });
}

function dataLunga(iso) {
  const d = /^\d{4}-\d{2}-\d{2}$/.test(String(iso))
    ? new Date(`${iso}T12:00:00`)
    : new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("it-IT", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

class HomeDoctorPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._categoria = null; // filtro categoria attivo
    this._gravita = null; // filtro gravità attivo
    this._ricerca = "";
    this._chiuse = new Set(); // tipi collassati dall'utente
    this._aperte = new Set(); // tipi aperti dall'utente (override default)
    this._ignoratiAperti = false; // sezione Ignorati chiusa di default
    this._inCorso = new Map(); // key -> {testo, azione, entityId, timer}
    this._confermaDisattiva = null; // key in attesa di conferma
    this._confermaDisinstalla = null; // key in attesa di conferma
    this._confermaRicarica = null; // key in attesa di conferma ricarica
    this._verifiche = new Map(); // key -> {nome, ultimo, timer} ricontrollo in attesa di esito
    this._esiti = new Map(); // key -> {ok, testo} esito verifica da mostrare in card
    this._avvisoTipo = "errore";
    this._ricercaTesto = ""; // testo ricerca grezzo (form intatto ai re-render)
    this._sensorMancanteDa = null;
    this._timerSensorMancante = null;
    this._controlloInCorso = false;
    this._controlloBaseline = null;
    this._timerControllo = null;
    this._timerConferma = null;
    this._avviso = "";
    this._timerAvviso = null;
    this._signature = "";
    this._built = false;
    this._scheda = "problemi";
    this._storicoSistema = null;
    this._storicoSistemaAt = 0;
    this._storicoSistemaKey = "";
    this._storicoSistemaErrore = "";
  }

  set hass(hass) {
    this._hass = hass;
    this._syncMenu();
    this._update();
  }

  set panel(panel) {
    this._panel = panel;
  }

  set route(route) {
    this._route = route;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._syncMenu();
  }

  // In modalità narrow (app mobile) la barra laterale è nascosta:
  // senza pulsante menu non si può cambiare schermata.
  _isNarrow() {
    if (this._narrow !== undefined && this._narrow !== null) {
      return Boolean(this._narrow);
    }
    return window.matchMedia("(max-width: 870px)").matches;
  }

  _buildMenu() {
    const bar = this.shadowRoot.querySelector("#topbar");
    if (!bar) return;
    bar.innerHTML = "";
    const logo = document.createElement("span");
    logo.className = "logo-tile";
    logo.setAttribute("aria-hidden", "true");
    logo.innerHTML = HD_LOGO_SVG;
    const titolo = document.createElement("div");
    titolo.className = "top-title";
    titolo.textContent = "Home Doctor";
    const useHaMenuButton = () => {
      if (!customElements.get("ha-menu-button")) return false;
      const btn = document.createElement("ha-menu-button");
      btn.classList.add("menu-btn");
      bar.replaceChildren(btn, logo, titolo);
      this._menuBtn = btn;
      this._syncMenu();
      return true;
    };
    if (!useHaMenuButton()) {
      // Fallback: pulsante nostro che dispatcha l'evento standard HA.
      const btn = document.createElement("button");
      btn.className = "menu-btn menu-fallback";
      btn.setAttribute("aria-label", "Apri menu");
      btn.innerHTML = '<ha-icon icon="mdi:menu"></ha-icon>';
      btn.addEventListener("click", () => {
        this.dispatchEvent(
          new CustomEvent("hass-toggle-menu", {
            bubbles: true,
            composed: true,
          })
        );
      });
      bar.replaceChildren(btn, logo, titolo);
      this._menuBtn = btn;
      // Se ha-menu-button viene definito dopo (caricamento lazy),
      // sostituisci il fallback con l'elemento standard.
      customElements
        .whenDefined("ha-menu-button")
        .then(() => useHaMenuButton())
        .catch(() => {});
    }
    this._syncMenu();
  }

  _syncMenu() {
    const bar = this.shadowRoot?.querySelector("#topbar");
    if (bar) bar.classList.toggle("narrow", this._isNarrow());
    const btn = this._menuBtn;
    if (btn && btn.tagName === "HA-MENU-BUTTON") {
      btn.hass = this._hass;
      btn.narrow = this._isNarrow();
    }
  }

  connectedCallback() {
    this._update();
  }

  _sensor() {
    const states = this._hass?.states || {};
    if (states["sensor.home_doctor_problemi"]) {
      return states["sensor.home_doctor_problemi"];
    }
    const ids = Object.keys(states).filter((id) => id.startsWith("sensor."));
    const bySuffix = ids
      .filter((id) => id.endsWith("home_doctor_problemi"))
      .sort();
    if (bySuffix.length) return states[bySuffix[0]];
    const byAttrs = ids
      .filter(
        (id) =>
          Array.isArray(states[id].attributes?.problemi) &&
          states[id].attributes?.conteggi_gravita
      )
      .sort();
    return byAttrs.length ? states[byAttrs[0]] : null;
  }

  _buttonControllo() {
    const states = this._hass?.states || {};
    const ids = Object.keys(states)
      .filter(
        (id) =>
          id.startsWith("button.") &&
          (id.endsWith("home_doctor_controllo_ora") ||
            id.endsWith("_controllo_ora"))
      )
      .sort();
    return ids[0] || null;
  }

  _build() {
    this.shadowRoot.innerHTML = `
      <style>${HomeDoctorPanel._css()}</style>
      <div class="page">
        <div class="topbar" id="topbar"></div>
        <header class="hero" id="hero"><div class="hero-texts">
          <p class="frase">Carico i problemi…</p>
          <p class="sub">Un momento: leggo l'ultimo controllo di Home Doctor.</p>
        </div></header>
        <nav class="schede" id="schede" aria-label="Sezioni Home Doctor"></nav>
        <section data-pane="problemi">
          <nav class="categorie" id="categorie" aria-label="Categorie di problemi"></nav>
          <div class="toolbar" id="toolbar"></div>
          <main id="contenuto"><div class="empty" role="status">
            <p>Carico i problemi…</p></div></main>
        </section>
        <section data-pane="setup" id="setup"></section>
        <section data-pane="salute" id="salute"></section>
        <section data-pane="sistema" id="sistema"></section>
      </div>`;
    this._built = true;
    this._buildMenu();

    this.shadowRoot.addEventListener("click", (ev) => {
      const scheda = ev.target.closest("[data-scheda]");
      if (scheda) {
        this._scheda = scheda.dataset.scheda;
        this._signature = "";
        this._update();
        return;
      }
      const azione = ev.target.closest("[data-azione]");
      if (azione) {
        this._gestisciAzione(azione);
        return;
      }
      if (ev.target.closest("[data-ignorati]")) {
        this._ignoratiAperti = !this._ignoratiAperti;
        this._update();
        return;
      }
      const cat = ev.target.closest("[data-categoria]");
      if (cat) {
        const id = cat.dataset.categoria;
        this._categoria = this._categoria === id ? null : id;
        this._update();
        return;
      }
      const grav = ev.target.closest("[data-gravita]");
      if (grav) {
        const id = grav.dataset.gravita;
        this._gravita = id === "tutte" || this._gravita === id ? null : id;
        this._update();
        return;
      }
      const testa = ev.target.closest("[data-sezione]");
      if (testa) {
        const tipo = testa.dataset.sezione;
        if (this._sezioneAperta(tipo)) {
          this._chiuse.add(tipo);
          this._aperte.delete(tipo);
        } else {
          this._aperte.add(tipo);
          this._chiuse.delete(tipo);
        }
        this._update();
        return;
      }
      if (ev.target.closest("[data-reset]")) {
        this._categoria = null;
        this._gravita = null;
        this._ricerca = "";
        this._ricercaTesto = "";
        const input = this.shadowRoot.querySelector("#ricerca");
        if (input) input.value = "";
        this._update();
        return;
      }
      if (ev.target.closest("[data-controllo]")) {
        this._controllaOra();
      }
    });

    this.shadowRoot.addEventListener("input", (ev) => {
      if (ev.target.id === "ricerca") {
        // Testo grezzo conservato a parte: un re-render da nuovi dati
        // non deve mai cancellare o riscrivere quanto digitato.
        this._ricercaTesto = ev.target.value;
        this._ricerca = ev.target.value.trim().toLowerCase();
        this._renderContenuto();
      }
    });
  }

  // --- Azioni sulle card -------------------------------------------------

  _vai(percorso) {
    // Solo pagine interne di Home Assistant proposte dal backend.
    if (!/^\/config\//.test(String(percorso || ""))) return;
    history.pushState(null, "", percorso);
    window.dispatchEvent(new Event("location-changed"));
  }

  _problemaDaChiave(key) {
    return (this._problemi || []).find((p) => p.key === key)
      || (this._ignorati || []).find((p) => p.key === key) || null;
  }

  _controllaOra() {
    if (this._controlloInCorso) return;
    const button = this._buttonControllo();
    if (!button) {
      this._mostraAvviso(
        "Pulsante di controllo non trovato: verifica che Home Doctor sia configurato.");
      this._update();
      return;
    }
    this._controlloInCorso = true;
    this._controlloBaseline =
      this._sensor()?.attributes?.ultimo_controllo || null;
    clearTimeout(this._timerControllo);
    this._timerControllo = setTimeout(() => {
      this._controlloInCorso = false;
      this._mostraAvviso(
        "Controllo non confermato: nessun nuovo esito ricevuto, riprova tra poco.");
      this._update();
    }, 90000);
    this._signature = "";
    this._update();
    Promise.resolve(
      this._hass.callService("button", "press", { entity_id: button })
    ).catch((err) => {
      clearTimeout(this._timerControllo);
      this._controlloInCorso = false;
      this._mostraAvviso(err?.message || "Controllo non riuscito.");
      this._update();
    });
  }

  // Registra una verifica in attesa: quando arriva un controllo più
  // recente di quello di partenza, l'esito viene mostrato in card
  // (ancora presente) o come avviso di successo (risolto).
  _avviaVerifica(key, nome) {
    const precedente = this._verifiche.get(key);
    if (precedente) clearTimeout(precedente.timer);
    this._esiti.delete(key);
    const timer = setTimeout(() => {
      this._verifiche.delete(key);
      const inCorso = this._inCorso.get(key);
      if (inCorso) { clearTimeout(inCorso.timer); this._inCorso.delete(key); }
      this._esiti.set(key, {
        ok: false,
        testo: "Verifica non confermata: nessun nuovo controllo ricevuto. Riprova tra poco.",
      });
      this._update();
    }, 90000);
    this._verifiche.set(key, {
      nome,
      ultimo: this._sensor()?.attributes?.ultimo_controllo || null,
      timer,
    });
  }

  _risolviVerifiche(problemi, sensor) {
    const ultimo = sensor?.attributes?.ultimo_controllo;
    if (this._controlloInCorso && ultimo
        && ultimo !== this._controlloBaseline) {
      clearTimeout(this._timerControllo);
      this._controlloInCorso = false;
    }
    if (!ultimo || !this._verifiche.size) return;
    const chiavi = new Set(problemi.map((p) => p.key));
    for (const [key, verifica] of [...this._verifiche]) {
      if (ultimo === verifica.ultimo) continue;
      clearTimeout(verifica.timer);
      this._verifiche.delete(key);
      const inCorso = this._inCorso.get(key);
      if (inCorso) { clearTimeout(inCorso.timer); this._inCorso.delete(key); }
      if (chiavi.has(key)) {
        this._esiti.set(key, {
          ok: false,
          testo: "Verifica: il problema è ancora presente. Segui i passi qui sopra o riprova tra qualche minuto.",
        });
      } else {
        this._esiti.delete(key);
        this._mostraAvviso(
          `Verifica completata: «${verifica.nome}» non è più segnalato.`,
          "successo");
      }
    }
  }

  _ricontrolla(key) {
    const problema = this._problemaDaChiave(key);
    const button = this._buttonControllo();
    if (!button) {
      this._mostraAvviso(
        "Pulsante di controllo non trovato: verifica che Home Doctor sia configurato.");
      this._update();
      return;
    }
    this._chiamaServizio(
      key, "ricontrolla", "Ricontrollo…",
      "button", "press", { entity_id: button },
      "Ricontrollo non riuscito.",
      undefined,
      { timeoutMs: 95000, verificaNome: problema?.nome || "Problema" }
    );
  }

  _gestisciAzione(btn) {
    const { azione, key, entity, automationId, giorni } = btn.dataset;
    if (azione === "apri-entita" && entity) {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          detail: { entityId: entity },
          bubbles: true,
          composed: true,
        })
      );
    } else if (azione === "apri-automazione") {
      if (automationId) {
        history.pushState(
          null,
          "",
          `/config/automation/edit/${encodeURIComponent(automationId)}`
        );
        window.dispatchEvent(new Event("location-changed"));
      } else if (entity) {
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId: entity },
            bubbles: true,
            composed: true,
          })
        );
      }
    } else if (azione === "apri-dispositivo" && btn.dataset.target) {
      this._vai(
        `/config/devices/device/${encodeURIComponent(btn.dataset.target)}`);
    } else if (azione === "apri-pagina" && btn.dataset.target) {
      this._vai(btn.dataset.target);
    } else if (azione === "apri-scheda" && btn.dataset.target) {
      this._scheda = btn.dataset.target;
      this._signature = "";
      this._update();
    } else if (azione === "ricontrolla" && key) {
      this._ricontrolla(key);
    } else if (azione === "ricarica" && key) {
      if (this._confermaRicarica !== key) {
        // Primo click: conferma inline esplicita, reset dopo pochi secondi.
        this._confermaRicarica = key;
        clearTimeout(this._timerConferma);
        this._timerConferma = setTimeout(() => {
          this._confermaRicarica = null;
          this._update();
        }, 6000);
        this._update();
        return;
      }
      clearTimeout(this._timerConferma);
      this._confermaRicarica = null;
      const problema = this._problemaDaChiave(key);
      this._chiamaServizio(
        key, "ricarica", "Ricarico e verifico…",
        "home_doctor", "ricarica_integrazione", { chiave: key },
        "Ricarica non riuscita: apri la pagina dell'integrazione per vedere cosa segnala.",
        undefined,
        { timeoutMs: 95000, verificaNome: problema?.nome || "Integrazione" }
      );
    } else if (azione === "ignora" && key) {
      this._chiamaServizio(
        key,
        "ignora",
        "Ignorato…",
        "home_doctor",
        "ignora_problema",
        { chiave: key, giorni: Number(giorni) || 0 },
        "Non è stato possibile ignorare il problema."
      );
    } else if (azione === "ripristina" && key) {
      this._chiamaServizio(
        key,
        "ripristina",
        "Ripristino…",
        "home_doctor",
        "ripristina_problema",
        { chiave: key },
        "Non è stato possibile ripristinare il problema."
      );
    } else if (azione === "apri-marketplace" && btn.dataset.repository) {
      const [owner, repository] = btn.dataset.repository.split("/");
      if (owner && repository) {
        // My link ufficiale: apre quel repository nel Marketplace
        // della propria istanza (gia' filtrato sul pacchetto).
        window.open(
          "https://my.home-assistant.io/redirect/marketplace_repository/" +
            `?owner=${encodeURIComponent(owner)}` +
            `&repository=${encodeURIComponent(repository)}`,
          "_blank",
          "noopener"
        );
      }
    } else if (azione === "disinstalla" && key) {
      if (this._confermaDisinstalla !== key) {
        // Primo click: conferma inline esplicita, reset dopo pochi secondi.
        this._confermaDisinstalla = key;
        clearTimeout(this._timerConferma);
        this._timerConferma = setTimeout(() => {
          this._confermaDisinstalla = null;
          this._update();
        }, 6000);
        this._update();
        return;
      }
      clearTimeout(this._timerConferma);
      this._confermaDisinstalla = null;
      this._chiamaServizio(
        key,
        "disinstalla",
        "Disinstallo…",
        "home_doctor",
        "disinstalla_marketplace",
        { chiave: key },
        "Non è stato possibile disinstallare dal Marketplace."
      );
    } else if (azione === "disattiva" && key && entity) {
      if (this._confermaDisattiva !== key) {
        // Primo click: chiede conferma inline, si resetta dopo pochi secondi.
        this._confermaDisattiva = key;
        clearTimeout(this._timerConferma);
        this._timerConferma = setTimeout(() => {
          this._confermaDisattiva = null;
          this._update();
        }, 4000);
        this._update();
        return;
      }
      clearTimeout(this._timerConferma);
      this._confermaDisattiva = null;
      this._chiamaServizio(
        key,
        "disattiva",
        "Disattivo…",
        "automation",
        "turn_off",
        { entity_id: entity },
        "Non è stato possibile disattivare l'automazione.",
        entity
      );
    }
  }

  _chiamaServizio(key, azione, testo, dominio, servizio, dati, errore, entityId, opzioni = {}) {
    if (this._inCorso.has(key)) return;
    if (opzioni.verificaNome) this._avviaVerifica(key, opzioni.verificaNome);
    // Lo stato "in corso" resta finché l'aggiornamento dal backend non
    // conferma l'esito (vedi _pulisciInCorso e _risolviVerifiche); il
    // timeout è una rete di sicurezza se l'aggiornamento non arriva.
    const timer = setTimeout(() => {
      this._inCorso.delete(key);
      this._update();
    }, opzioni.timeoutMs || 10000);
    this._inCorso.set(key, { testo, azione, entityId, timer });
    this._update();
    Promise.resolve(this._hass.callService(dominio, servizio, dati)).catch(
      (err) => {
        clearTimeout(timer);
        this._inCorso.delete(key);
        const verifica = this._verifiche.get(key);
        if (verifica) {
          clearTimeout(verifica.timer);
          this._verifiche.delete(key);
        }
        // Errore in pagina, senza perdere ricerca/filtri già impostati.
        this._mostraAvviso(err?.message || errore);
        this._update();
      }
    );
  }

  _mostraAvviso(testo, tipo = "errore") {
    this._avviso = testo;
    this._avvisoTipo = tipo;
    clearTimeout(this._timerAvviso);
    this._timerAvviso = setTimeout(() => {
      this._avviso = "";
      this._update();
    }, tipo === "successo" ? 10000 : 8000);
  }

  // Rimuove gli stati "in corso" ormai confermati dai nuovi dati.
  _pulisciInCorso(problemi, ignorati) {
    if (!this._inCorso.size) return;
    const chiaviProblemi = new Set(problemi.map((p) => p.key));
    const chiaviIgnorati = new Set(ignorati.map((p) => p.key));
    for (const [key, stato] of [...this._inCorso]) {
      const confermato =
        (stato.azione === "ignora" && chiaviIgnorati.has(key)) ||
        (stato.azione === "ripristina" && chiaviProblemi.has(key)) ||
        (stato.azione === "disattiva" &&
          this._hass?.states?.[stato.entityId]?.state === "off") ||
        (stato.azione === "disinstalla" && !chiaviProblemi.has(key));
      if (confermato) {
        clearTimeout(stato.timer);
        this._inCorso.delete(key);
      }
    }
  }

  _sezioneAperta(tipo) {
    if (this._aperte.has(tipo)) return true;
    if (this._chiuse.has(tipo)) return false;
    // Default: fantasmi chiusi se sono tanti; con filtri attivi tutto aperto.
    if (this._categoria || this._gravita || this._ricerca) return true;
    if (tipo === "ghost") {
      const n = (this._problemi || []).filter((p) => p.tipo === "ghost").length;
      return n <= 10;
    }
    return true;
  }

  _filtrati(problemi) {
    const cat = CATEGORIE.find((c) => c.id === this._categoria);
    return problemi.filter((p) => {
      if (cat && !cat.tipi.includes(p.tipo)) return false;
      if (this._gravita && p.gravita !== this._gravita) return false;
      if (this._ricerca) {
        const testo = `${p.nome} ${p.entity_id} ${p.dispositivo || ""} ${(
          p.entita || []
        ).join(" ")} ${p.dettaglio || ""}`.toLowerCase();
        if (!testo.includes(this._ricerca)) return false;
      }
      return true;
    });
  }

  _update() {
    if (!this._hass) return;
    if (!this._built) this._build();
    if (!this._hass.user?.is_admin) {
      const hero = this.shadowRoot.querySelector("#hero");
      if (hero) hero.innerHTML = `<div class="hero-texts"><p class="frase">Solo amministratori</p>
        <p class="sub">Questo pannello è riservato agli amministratori di Home Assistant.</p></div>`;
      for (const id of ["#schede", "#categorie", "#toolbar", "#contenuto", "#setup", "#salute", "#sistema"]) {
        const el = this.shadowRoot.querySelector(id);
        if (el) el.innerHTML = "";
      }
      return;
    }
    const sensor = this._sensor();
    if (!sensor) {
      // Mai schermata vuota/niente attesa muta: prima "carico", poi
      // errore in pagina con cosa controllare. Ricerca e filtri
      // restano come l'utente li ha lasciati.
      if (!this._sensorMancanteDa) {
        this._sensorMancanteDa = Date.now();
        clearTimeout(this._timerSensorMancante);
        this._timerSensorMancante = setTimeout(() => {
          this._signature = "";
          this._update();
        }, 8000);
      }
      const attesaLunga = Date.now() - this._sensorMancanteDa >= 8000;
      const firmaMancante = `sensor-mancante:${attesaLunga}:${this._avviso}`;
      if (firmaMancante === this._signature) return;
      this._signature = firmaMancante;
      this._renderHero(null, [], []);
      const contenuto = this.shadowRoot.querySelector("#contenuto");
      if (contenuto) {
        contenuto.innerHTML = attesaLunga
          ? `<div class="empty" role="alert"><h2>Dati non disponibili</h2>
             <p>Non trovo il sensore dei problemi di Home Doctor.
             Verifica in Impostazioni → Dispositivi e servizi che
             l'integrazione sia configurata e caricata, poi riapri
             questo pannello.</p></div>`
          : `<div class="empty" role="status"><p>Carico i problemi…</p></div>`;
      }
      return;
    }
    this._sensorMancanteDa = null;
    clearTimeout(this._timerSensorMancante);
    const problemi = sensor?.attributes?.problemi || [];
    const ignorati = sensor?.attributes?.problemi_ignorati || [];
    const storico = sensor?.attributes?.storico_punteggio || [];
    this._problemi = problemi;
    this._ignorati = ignorati;
    this._pulisciInCorso(problemi, ignorati);
    this._risolviVerifiche(problemi, sensor);
    const signature = JSON.stringify([
      sensor?.entity_id,
      problemi,
      ignorati,
      storico,
      sensor?.attributes?.punteggio_salute,
      sensor?.attributes?.ultimo_controllo,
      sensor?.attributes?.risorse_sistema,
      sensor?.attributes?.setup_checklist,
      sensor?.attributes?.health_check,
      this._scheda,
      this._categoria,
      this._gravita,
      this._statiSistema(sensor),
      this._storicoSistema,
      this._storicoSistemaErrore,
      [...this._chiuse],
      [...this._aperte],
      this._ignoratiAperti,
      [...this._inCorso.keys()],
      this._confermaDisattiva,
      this._confermaDisinstalla,
      this._confermaRicarica,
      [...this._verifiche.keys()],
      [...this._esiti.entries()],
      this._controlloInCorso,
      this._avviso,
      this._avvisoTipo,
      // Gli stati delle automazioni decidono se mostrare "Disattiva".
      problemi
        .filter((p) => p.entity_id?.startsWith("automation."))
        .map((p) => this._hass.states?.[p.entity_id]?.state),
    ]);
    if (signature === this._signature) return;
    this._signature = signature;
    // Form intatto: se l'utente sta scrivendo nella ricerca, un
    // aggiornamento dati non deve cancellare testo, cursore o focus.
    const inputPrima = this.shadowRoot.querySelector("#ricerca");
    const ricercaAttiva = inputPrima
      && this.shadowRoot.activeElement === inputPrima;
    const selezione = ricercaAttiva
      ? [inputPrima.selectionStart, inputPrima.selectionEnd] : null;
    this._renderHero(sensor, problemi, storico);
    this._renderSchede(sensor, problemi);
    this._renderCategorie(problemi);
    this._renderToolbar(problemi);
    this._renderContenuto();
    this._renderSetupHealth(sensor);
    this._renderSistema(sensor);
    if (ricercaAttiva) {
      const inputDopo = this.shadowRoot.querySelector("#ricerca");
      if (inputDopo) {
        inputDopo.value = this._ricercaTesto;
        inputDopo.focus();
        try {
          inputDopo.setSelectionRange(selezione[0], selezione[1]);
        } catch (e) { /* selezione non ripristinabile: testo salvo */ }
      }
    }
    if (this._scheda === "sistema") this._caricaStoricoSistema(sensor);
  }

  _renderSchede(sensor, problemi) {
    const el = this.shadowRoot.querySelector("#schede");
    if (!el) return;
    const checklist = sensor?.attributes?.setup_checklist || [];
    const setup = checklist.filter((v) => v.stato === "da_configurare").length;
    const health = sensor?.attributes?.health_check;
    const salute = health?.sezioni && Object.keys(health.sezioni).length
      ? Number(health.problemi) || 0 : 0;
    const sistemaProblemi = problemi.filter((p) => p.tipo === "system_resource").length;
    const schede = [
      ["problemi", "Problemi", "mdi:alert-circle-outline", problemi.length],
      ["setup", "Setup", "mdi:clipboard-check-outline", setup],
      ["salute", "Salute", "mdi:heart-pulse", salute],
      ["sistema", "Sistema", "mdi:monitor-dashboard", sistemaProblemi || "OK"],
    ];
    el.innerHTML = schede.map(([id, label, icon, badge]) => `
      <button class="scheda ${this._scheda === id ? "attiva" : ""}"
        data-scheda="${id}" aria-pressed="${this._scheda === id}">
        <ha-icon icon="${icon}"></ha-icon>${label}
        <span class="scheda-badge">${badge}</span>
      </button>`).join("");
    for (const pane of this.shadowRoot.querySelectorAll("[data-pane]")) {
      pane.hidden = pane.dataset.pane !== this._scheda;
    }
  }

  _sensoriSistema(sensor) {
    const risorse = sensor?.attributes?.risorse_sistema || {};
    const principali = { ...(risorse.sensori || {}) };
    const dettaglio = { ...(risorse.sensori_dettaglio || {}) };
    const states = this._hass?.states || {};
    const cerca = (regex, unita) => Object.keys(states).filter((id) => {
      if (!id.startsWith("sensor.")) return false;
      const st = states[id];
      const u = st.attributes?.unit_of_measurement || "";
      return regex.test(id.slice(7)) && (!unita || u === unita)
        && Number.isFinite(Number(st.state));
    }).sort((a, b) => a.length - b.length || a.localeCompare(b))[0];
    principali.cpu ||= cerca(/(processor_use|processor_usage|cpu_use|cpu_usage|utilizzo_del_processore|utilizzo_cpu|uso_cpu)$/, "%");
    principali.ram ||= cerca(/(memory_use_percent|memory_usage_percent|utilizzo_della_memoria_2|utilizzo_memoria|uso_ram)$/, "%");
    principali.temperature ||= cerca(/(processor_temperature|cpu_temperature|temperatura_del_processore|temperatura_cpu)$/);
    dettaglio.swap ||= cerca(/(swap_use_percent|swap_usage_percent|utilizzo_swap|uso_swap)$/, "%");
    dettaglio.memory_used ||= cerca(/(memory_use|memory_usage|utilizzo_della_memoria|utilizzo_memoria|uso_memoria)$/);
    if (states[dettaglio.memory_used]?.attributes?.unit_of_measurement === "%") delete dettaglio.memory_used;
    dettaglio.memory_free ||= cerca(/(memory_free|free_memory|memoria_libera)$/);
    dettaglio.disk_used ||= cerca(/(disk_use|disk_usage|utilizzo_del_disco|utilizzo_disco|uso_disco)$/);
    if (states[dettaglio.disk_used]?.attributes?.unit_of_measurement === "%") delete dettaglio.disk_used;
    dettaglio.disk_free ||= cerca(/(disk_free|free_disk|spazio_libero_su_disco|disco_libero)$/);
    dettaglio.load_1 ||= cerca(/(load_1_min|load_1m|carico_1_min)$/);
    dettaglio.load_5 ||= cerca(/(load_5_min|load_5m|carico_5_min)$/);
    dettaglio.load_15 ||= cerca(/(load_15_min|load_15m|carico_15_min)$/);
    dettaglio.last_boot ||= Object.keys(states).filter((id) =>
      id.startsWith("sensor.") && /(last_boot|tempo_di_attivita|ultimo_avvio|uptime)$/.test(id.slice(7))
    ).sort((a, b) => a.length - b.length)[0];
    return { principali, dettaglio };
  }

  _statiSistema(sensor) {
    const { principali, dettaglio } = this._sensoriSistema(sensor);
    return [...Object.values(principali), ...Object.values(dettaglio)]
      .map((id) => [id, this._hass?.states?.[id]?.state]);
  }

  async _caricaStoricoSistema(sensor) {
    const { principali } = this._sensoriSistema(sensor);
    const ids = [principali.cpu, principali.ram, principali.temperature].filter(Boolean);
    if (!ids.length || !this._hass?.callWS) return;
    const key = ids.join(",");
    if (this._storicoSistemaKey === key && Date.now() - this._storicoSistemaAt < 300000) return;
    this._storicoSistemaKey = key;
    this._storicoSistemaAt = Date.now();
    const fine = new Date();
    const inizio = new Date(fine.getTime() - 24 * 3600 * 1000);
    try {
      const risposta = await this._hass.callWS({
        type: "history/history_during_period",
        start_time: inizio.toISOString(),
        end_time: fine.toISOString(),
        entity_ids: ids,
        minimal_response: true,
        no_attributes: true,
      });
      this._storicoSistema = risposta || {};
      this._storicoSistemaErrore = "";
    } catch (err) {
      this._storicoSistema = {};
      this._storicoSistemaErrore = err?.message || "Storico non disponibile";
    }
    this._signature = "";
    this._update();
  }

  _puntiStorico(entityId) {
    const serie = this._storicoSistema?.[entityId] || [];
    return serie.map((p) => {
      const valore = Number(p.s ?? p.state);
      const quando = p.lu ? p.lu * 1000
        : new Date(p.last_changed || p.last_updated || p.lc || 0).getTime();
      return { valore, quando };
    }).filter((p) => Number.isFinite(p.valore) && p.quando > 0);
  }

  _graficoSistema(titolo, serie) {
    const presenti = serie.filter((x) => x.entityId);
    if (!presenti.length) return `<div class="card sistema-card"><strong>${titolo}</strong>
      <p class="sub">Sensori non trovati: aggiungi System Monitor.</p></div>`;
    if (!this._storicoSistema) return `<div class="card sistema-card"><strong>${titolo}</strong>
      <p class="sub">Carico lo storico 24 ore…</p></div>`;
    if (this._storicoSistemaErrore) return `<div class="card sistema-card"><strong>${titolo}</strong>
      <p class="sub">Storico non disponibile: ${escapeHtml(this._storicoSistemaErrore)}</p></div>`;
    const W = 320, H = 96, PAD = 8;
    const fine = Date.now(), inizio = fine - 24 * 3600 * 1000;
    const linee = presenti.map((x) => ({ ...x, punti: this._puntiStorico(x.entityId) }));
    const valori = linee.flatMap((x) => x.punti.map((p) => p.valore));
    if (!valori.length) return `<div class="card sistema-card"><strong>${titolo}</strong>
      <p class="sub">Nessun dato nelle ultime 24 ore.</p></div>`;
    let max = Math.max(...valori, 10);
    max = Math.ceil(max / 10) * 10;
    const paths = linee.map((x) => {
      const punti = x.punti.map((p) => {
        const px = PAD + Math.max(0, Math.min(1, (p.quando - inizio) / (fine - inizio))) * (W - 2 * PAD);
        const py = H - PAD - (Math.max(0, p.valore) / max) * (H - 2 * PAD);
        return `${px.toFixed(1)},${py.toFixed(1)}`;
      }).join(" ");
      return punti ? `<polyline points="${punti}" fill="none" stroke="${x.colore}" stroke-width="2" stroke-linejoin="round"/>` : "";
    }).join("");
    const legenda = linee.map((x) =>
      `<span><i style="background:${x.colore}"></i>${x.label}</span>`).join("");
    return `<div class="card sistema-card"><strong>${titolo}</strong>
      <svg class="sistema-graph" viewBox="0 0 ${W} ${H}" role="img" aria-label="${titolo}, ultime 24 ore, massimo ${max}">
        <line x1="${PAD}" y1="${H - PAD}" x2="${W - PAD}" y2="${H - PAD}" stroke="rgba(255,255,255,.09)"/>
        ${paths}</svg>
      <div class="sistema-legenda">${legenda}<span>max ${max}</span></div></div>`;
  }

  _gaugeSistema(label, entityId, unita, giallo, rosso) {
    const st = entityId ? this._hass?.states?.[entityId] : null;
    const valore = Number(st?.state);
    if (!st || !Number.isFinite(valore)) return `<div class="card sistema-card gauge-card">
      <div class="gauge-vuoto">—</div><div class="gauge-nome">${label}</div>
      <div class="gauge-stato neutro">Sensore non trovato</div></div>`;
    const pct = Math.max(0, Math.min(100, valore));
    const colore = valore >= rosso ? "#F87171"
      : valore >= giallo ? "#FBBF24"
      : "#34D399";
    const stato = valore >= rosso ? "Critico" : valore >= giallo ? "Da guardare" : "Nella norma";
    const r = 42, cx = 50, cy = 50;
    const a = Math.PI * (1 - pct / 100);
    const x = cx + r * Math.cos(a), y = cy - r * Math.sin(a);
    const arco = pct > 0 ? `<path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}"
      fill="none" stroke="${colore}" stroke-width="9" stroke-linecap="round"/>` : "";
    const testo = `${valore.toLocaleString("it-IT", { maximumFractionDigits: 1 })} ${unita}`;
    return `<div class="card sistema-card gauge-card">
      <svg viewBox="0 0 100 58" class="sistema-graph" role="img" aria-label="${label} ${testo}, ${stato}">
        <path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}" fill="none"
          stroke="rgba(255,255,255,.09)" stroke-width="9" stroke-linecap="round"/>${arco}</svg>
      <div class="gauge-valore">${testo}</div>
      <div class="gauge-nome">${label}</div>
      <div class="gauge-stato" style="color:${colore}">✓ ${stato}</div></div>`;
  }

  _valoreDettaglio(entityId) {
    const st = entityId ? this._hass?.states?.[entityId] : null;
    if (!st || ["unknown", "unavailable"].includes(st.state)) return null;
    const unita = st.attributes?.unit_of_measurement || "";
    if (st.attributes?.device_class === "timestamp" || /^\d{4}-\d{2}-\d{2}T/.test(st.state)) {
      const d = new Date(st.state);
      if (!Number.isNaN(d.getTime())) return d.toLocaleString("it-IT", {
        day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
    }
    const n = Number(st.state);
    if (Number.isFinite(n)) return `${n.toLocaleString("it-IT", { maximumFractionDigits: 2 })}${unita ? ` ${unita}` : ""}`;
    return st.state;
  }

  _renderSistema(sensor) {
    const el = this.shadowRoot.querySelector("#sistema");
    if (!el) return;
    const { principali, dettaglio } = this._sensoriSistema(sensor);
    const righe = [
      ["RAM utilizzata", dettaglio.memory_used],
      ["RAM libera", dettaglio.memory_free],
      ["Disco utilizzato", dettaglio.disk_used],
      ["Disco libero", dettaglio.disk_free],
    ].map(([label, id]) => [label, this._valoreDettaglio(id)]);
    const carichi = [dettaglio.load_1, dettaglio.load_5, dettaglio.load_15]
      .map((id) => this._valoreDettaglio(id));
    if (carichi.some(Boolean)) righe.push(["Carico 1 / 5 / 15 min", carichi.map((v) => v || "—").join(" / ")]);
    righe.push(["Ultimo avvio", this._valoreDettaglio(dettaglio.last_boot)]);
    const dettagli = righe.filter(([, v]) => v).map(([label, v]) =>
      `<li><span>${label}</span><strong>${escapeHtml(v)}</strong></li>`).join("");
    el.innerHTML = `
      <section class="sezione"><div class="sezione-head statica">
        <ha-icon icon="mdi:chart-gauge"></ha-icon><span class="sezione-label">Risorse</span></div>
        <div class="sistema-gauges">
          ${this._gaugeSistema("CPU", principali.cpu, "%", 70, 90)}
          ${this._gaugeSistema("RAM", principali.ram, "%", 70, 90)}
          ${this._gaugeSistema("Temp. CPU", principali.temperature, "°C", 65, 80)}
          ${this._gaugeSistema("Swap", dettaglio.swap, "%", 50, 80)}
        </div></section>
      <div class="sistema-grid">
        <section class="sezione"><div class="sezione-head statica">
          <ha-icon icon="mdi:magnify"></ha-icon><span class="sezione-label">Dettagli</span></div>
          <div class="card sistema-card">${dettagli
            ? `<ul class="sistema-rows">${dettagli}</ul>`
            : `<p class="sub">Sensori dettaglio non trovati: aggiungi System Monitor.</p>`}</div>
        </section>
        <section class="sezione"><div class="sezione-head statica">
          <ha-icon icon="mdi:chart-line"></ha-icon><span class="sezione-label">Andamento 24 ore</span></div>
          ${this._graficoSistema("CPU e RAM", [
            { label: "CPU", entityId: principali.cpu, colore: "#6FA8BB" },
            { label: "RAM", entityId: principali.ram, colore: "#FBBF24" },
          ])}
          <div style="height:12px"></div>
          ${this._graficoSistema("Temperatura", [
            { label: "Temp. CPU", entityId: principali.temperature, colore: "#F87171" },
          ])}
        </section>
      </div>`;
  }

  _graficoStorico(storico, colore) {
    const punti = (Array.isArray(storico) ? storico : [])
      .filter((s) => s && Number.isFinite(Number(s.punteggio)) && s.data)
      .sort((a, b) => String(a.data).localeCompare(String(b.data)))
      .slice(-30);
    if (punti.length < 2) {
      return `
        <div class="storico">
          <div class="storico-titolo">Storico punteggio</div>
          <p class="storico-vuoto">Lo storico si costruisce giorno dopo giorno</p>
        </div>`;
    }
    const W = 260;
    const H = 64;
    const PAD = 6;
    const valori = punti.map((s) => Number(s.punteggio));
    let min = Math.min(...valori);
    let max = Math.max(...valori);
    if (max - min < 10) {
      min = Math.max(0, min - 5);
      max = Math.min(100, max + 5);
    }
    const x = (i) => PAD + (i / (punti.length - 1)) * (W - 2 * PAD);
    const y = (v) => H - PAD - ((v - min) / (max - min)) * (H - 2 * PAD);
    const coords = punti.map((s, i) => [x(i), y(Number(s.punteggio))]);
    const linea = coords.map(([cx, cy]) => `${cx.toFixed(1)},${cy.toFixed(1)}`).join(" ");
    const area = `${PAD},${H - 1} ${linea} ${(W - PAD).toFixed(1)},${H - 1}`;
    const cerchi = punti
      .map((s, i) => {
        const [cx, cy] = coords[i];
        const ultimo = i === punti.length - 1;
        return `
          <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="8"
            fill="transparent"><title>${escapeHtml(dataLunga(s.data))}: ${Number(s.punteggio)}</title></circle>
          ${ultimo ? `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="3.2" fill="${colore}"></circle>` : ""}`;
      })
      .join("");
    const primo = punti[0];
    const ultimoPunto = punti[punti.length - 1];
    return `
      <div class="storico">
        <div class="storico-titolo">Storico punteggio · ultimi ${punti.length} giorni</div>
        <svg viewBox="0 0 ${W} ${H}" role="img"
          aria-label="Andamento punteggio salute: da ${Number(primo.punteggio)} a ${Number(ultimoPunto.punteggio)}, minimo ${Math.min(...valori)}, massimo ${Math.max(...valori)}">
          <polygon points="${area}" fill="${colore}" opacity="0.14"></polygon>
          <polyline points="${linea}" fill="none" stroke="${colore}"
            stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></polyline>
          ${cerchi}
        </svg>
        <div class="storico-date">
          <span>${escapeHtml(dataBreve(primo.data))} · ${Number(primo.punteggio)}</span>
          <span>min ${Math.min(...valori)} · max ${Math.max(...valori)}</span>
          <span>${escapeHtml(dataBreve(ultimoPunto.data))} · ${Number(ultimoPunto.punteggio)}</span>
        </div>
      </div>`;
  }

  _renderHero(sensor, problemi, storico) {
    const el = this.shadowRoot.querySelector("#hero");
    if (!sensor) {
      const attesaLunga = this._sensorMancanteDa
        && Date.now() - this._sensorMancanteDa >= 8000;
      el.innerHTML = `
        <div class="hero-texts">
          <p class="frase">${attesaLunga ? "Dati non disponibili" : "Carico i problemi…"}</p>
          <p class="sub">${attesaLunga
            ? "Verifica che l'integrazione Home Doctor sia configurata e caricata."
            : "Un momento: leggo l'ultimo controllo di Home Doctor."}</p>
        </div>`;
      return;
    }
    const punteggio =
      sensor.attributes.punteggio_salute ?? punteggioSalute(problemi);
    const colore = coloreSalute(punteggio);
    const raggio = 34;
    const circonferenza = 2 * Math.PI * raggio;
    const arco = (punteggio / 100) * circonferenza;
    const conteggi = { alta: 0, media: 0, bassa: 0 };
    for (const p of problemi) if (p.gravita in conteggi) conteggi[p.gravita] += 1;
    const ultimo = sensor.attributes.ultimo_controllo;
    const risorse = sensor.attributes.risorse_sistema;
    const notaRisorse =
      risorse && risorse.sensori && Object.keys(risorse.sensori).length === 0
        ? " · Risorse di sistema non monitorate: aggiungi l'integrazione System Monitor"
        : "";
    const ultimoTxt = ultimo
      ? `Ultimo controllo: ${new Date(ultimo).toLocaleString("it-IT", {
          day: "numeric",
          month: "short",
          hour: "2-digit",
          minute: "2-digit",
        })}`
      : "";
    const riepilogo =
      problemi.length === 0
        ? "Nessun problema rilevato"
        : `${problemi.length} ${problemi.length === 1 ? "problema" : "problemi"}` +
          (conteggi.alta ? ` · ${conteggi.alta} urgenti` : "") +
          (conteggi.media ? ` · ${conteggi.media} da guardare` : "") +
          (conteggi.bassa ? ` · ${conteggi.bassa} lievi` : "");
    // Riepilogo setup/health in testata (render approvato): solo se i
    // dati ci sono davvero (checklist non vuota, health eseguito).
    const checklist = sensor.attributes.setup_checklist;
    const setupDaFare = Array.isArray(checklist)
      ? checklist.filter((v) => v.stato === "da_configurare").length
      : null;
    const health = sensor.attributes.health_check;
    const healthProblemi =
      health && health.sezioni && Object.keys(health.sezioni).length
        ? Number(health.problemi) || 0
        : null;
    const riepilogoSetupHealth =
      (setupDaFare !== null && checklist.length
        ? ` · <strong>Setup: ${setupDaFare} da configurare</strong>`
        : "") +
      (healthProblemi !== null
        ? ` · <strong>Health check: ${healthProblemi} ${
            healthProblemi === 1 ? "problema" : "problemi"
          }</strong>`
        : "");
    el.innerHTML = `
      <div class="ring" role="img" aria-label="Punteggio salute casa ${punteggio} su 100">
        <svg viewBox="0 0 84 84" width="84" height="84">
          <circle cx="42" cy="42" r="${raggio}" fill="none"
            stroke="rgba(255,255,255,.09)" stroke-width="8"></circle>
          <circle cx="42" cy="42" r="${raggio}" fill="none"
            stroke="${colore}" stroke-width="8" stroke-linecap="round"
            stroke-dasharray="${arco.toFixed(1)} ${circonferenza.toFixed(1)}"
            transform="rotate(-90 42 42)"></circle>
        </svg>
        <div class="ring-num" style="color:${colore}">${punteggio}</div>
      </div>
      <div class="hero-texts">
        <p class="frase" style="color:${colore}">${fraseSalute(punteggio, problemi.length)}</p>
        <p class="sub">${escapeHtml(riepilogo)}${ultimoTxt ? ` · ${escapeHtml(ultimoTxt)}` : ""}${riepilogoSetupHealth}${escapeHtml(notaRisorse)}</p>
      </div>
      ${this._graficoStorico(storico, colore)}
      <button class="controllo" data-controllo
        ${this._controlloInCorso ? "disabled" : ""}>
        <ha-icon icon="mdi:refresh"></ha-icon>
        <span>${this._controlloInCorso ? "Controllo in corso…" : "Controlla ora"}</span>
      </button>`;
  }

  _renderCategorie(problemi) {
    const el = this.shadowRoot.querySelector("#categorie");
    el.innerHTML = CATEGORIE.map((cat) => {
      const n = problemi.filter((p) => cat.tipi.includes(p.tipo)).length;
      const attiva = this._categoria === cat.id;
      return `
        <button class="cat ${attiva ? "attiva" : ""} ${n === 0 ? "vuota" : ""}"
          data-categoria="${cat.id}" aria-pressed="${attiva}"
          title="${attiva ? "Mostra tutto" : `Filtra: ${cat.label}`}">
          <span class="cat-icon" style="color:${cat.color};background:color-mix(in srgb, ${cat.color} 14%, transparent)">
            <ha-icon icon="${cat.icon}"></ha-icon>
          </span>
          <span class="cat-num">${n}</span>
          <span class="cat-label">${cat.label}</span>
        </button>`;
    }).join("");
  }

  _renderToolbar(problemi) {
    const el = this.shadowRoot.querySelector("#toolbar");
    if (!problemi.length) {
      el.innerHTML = "";
      return;
    }
    const chip = (id, label, color) => `
      <button class="chip ${this._gravita === id || (id === "tutte" && !this._gravita) ? "attiva" : ""}"
        data-gravita="${id}" aria-pressed="${this._gravita === id}">
        ${color ? `<span class="dot" style="background:${color}"></span>` : ""}${label}
      </button>`;
    el.innerHTML = `
      <div class="chips" role="group" aria-label="Filtro gravità">
        ${chip("tutte", "Tutte")}
        ${chip("alta", "Urgenti", GRAVITA.alta.color)}
        ${chip("media", "Da guardare", GRAVITA.media.color)}
        ${chip("bassa", "Lievi", GRAVITA.bassa.color)}
      </div>
      <label class="search">
        <ha-icon icon="mdi:magnify"></ha-icon>
        <input id="ricerca" type="search" placeholder="Cerca dispositivo o entità…"
          value="${escapeHtml(this._ricercaTesto)}" aria-label="Cerca tra i problemi">
      </label>`;
  }

  _azioniCard(p, ignorato) {
    const inCorso = this._inCorso.get(p.key);
    const parti = [];
    const entitaEsiste =
      p.entity_id && this._hass?.states?.[p.entity_id] !== undefined;
    const isAutomazione = p.entity_id?.startsWith("automation.");
    const iconaAzione = {
      open_entity: "mdi:open-in-new",
      open_device: "mdi:devices",
      open_automation: "mdi:robot-outline",
      open_page: "mdi:open-in-new",
      open_integration: "mdi:puzzle-outline",
      open_panel_tab: "mdi:view-dashboard-outline",
      open_marketplace: "mdi:store-outline",
      recheck: "mdi:refresh",
      reload_integration: "mdi:restart",
    };
    // Azioni guidate dal backend (solo sicure). "ignore" diventa i
    // due pulsanti storici 30 giorni/sempre; su una card ignorata
    // ricontrollo e ricarica non hanno senso (esito fuorviante).
    const guidate = Array.isArray(p.actions) ? p.actions : null;
    if (guidate) {
      for (const azione of guidate) {
        if (!azione || azione.kind === "ignore") continue;
        if (ignorato && ["recheck", "reload_integration"].includes(azione.kind)) continue;
        if (inCorso && ["recheck", "reload_integration"].includes(azione.kind)) continue;
        const label = escapeHtml(azione.label || "Apri");
        const icona = iconaAzione[azione.kind] || "mdi:open-in-new";
        if (azione.kind === "open_entity") {
          if (!entitaEsiste && azione.target !== p.entity_id) continue;
          parti.push(`
            <button class="azione" data-azione="apri-entita"
              data-entity="${escapeHtml(azione.target || p.entity_id)}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "open_automation") {
          const isId = azione.target && azione.target !== p.entity_id;
          parti.push(`
            <button class="azione" data-azione="apri-automazione"
              data-entity="${escapeHtml(p.entity_id)}"
              ${isId ? `data-automation-id="${escapeHtml(azione.target)}"` : ""}>
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "open_device") {
          parti.push(`
            <button class="azione" data-azione="apri-dispositivo"
              data-target="${escapeHtml(azione.target || "")}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "open_page" || azione.kind === "open_integration") {
          parti.push(`
            <button class="azione" data-azione="apri-pagina"
              data-target="${escapeHtml(azione.target || "")}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "open_panel_tab") {
          parti.push(`
            <button class="azione" data-azione="apri-scheda"
              data-target="${escapeHtml(azione.target || "")}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "open_marketplace") {
          parti.push(`
            <button class="azione" data-azione="apri-marketplace"
              data-repository="${escapeHtml(azione.target || "")}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "recheck") {
          parti.push(`
            <button class="azione primaria" data-azione="ricontrolla"
              data-key="${escapeHtml(p.key)}">
              <ha-icon icon="${icona}"></ha-icon>${label}
            </button>`);
        } else if (azione.kind === "reload_integration"
            && azione.requires_confirmation) {
          const conferma = this._confermaRicarica === p.key;
          parti.push(`
            <button class="azione ${conferma ? "conferma" : ""}"
              data-azione="ricarica" data-key="${escapeHtml(p.key)}"
              aria-label="${conferma ? "Conferma ricarica integrazione" : "Ricarica integrazione"}">
              <ha-icon icon="${icona}"></ha-icon>${conferma ? "Confermi ricarica?" : label}
            </button>`);
        }
      }
    } else {
      // Backend precedente senza guida: azioni storiche + ricontrollo.
      if (isAutomazione) {
        parti.push(`
          <button class="azione" data-azione="apri-automazione"
            data-entity="${escapeHtml(p.entity_id)}"
            ${p.automation_id ? `data-automation-id="${escapeHtml(p.automation_id)}"` : ""}>
            <ha-icon icon="mdi:robot-outline"></ha-icon>Apri automazione
          </button>`);
      }
      if (entitaEsiste) {
        parti.push(`
          <button class="azione" data-azione="apri-entita"
            data-entity="${escapeHtml(p.entity_id)}">
            <ha-icon icon="mdi:open-in-new"></ha-icon>Apri entità
          </button>`);
      }
      if (!ignorato && !inCorso) {
        parti.push(`
          <button class="azione primaria" data-azione="ricontrolla"
            data-key="${escapeHtml(p.key)}">
            <ha-icon icon="mdi:refresh"></ha-icon>Ricontrolla ora
          </button>`);
      }
    }
    if (inCorso) {
      parti.push(
        `<span class="azione-stato" role="status"><ha-icon icon="mdi:progress-clock"></ha-icon>${escapeHtml(inCorso.testo)}</span>`
      );
    } else if (ignorato) {
      parti.push(`
        <button class="azione primaria" data-azione="ripristina"
          data-key="${escapeHtml(p.key)}">
          <ha-icon icon="mdi:eye-outline"></ha-icon>Ripristina
        </button>`);
    } else {
      if (
        isAutomazione &&
        this._hass?.states?.[p.entity_id]?.state !== "off"
      ) {
        const conferma = this._confermaDisattiva === p.key;
        parti.push(`
          <button class="azione ${conferma ? "conferma" : ""}"
            data-azione="disattiva" data-key="${escapeHtml(p.key)}"
            data-entity="${escapeHtml(p.entity_id)}"
            aria-label="${conferma ? "Conferma disattivazione" : "Disattiva automazione"}">
            <ha-icon icon="mdi:power"></ha-icon>${conferma ? "Confermi?" : "Disattiva"}
          </button>`);
      }
      if (
        p.tipo === "marketplace_unused" &&
        p.marketplace_repository &&
        (p.entita || []).length <= 1 &&
        this._hass?.user?.is_admin
      ) {
        const conferma = this._confermaDisinstalla === p.key;
        parti.push(`
          <button class="azione ${conferma ? "conferma" : ""}"
            data-azione="disinstalla" data-key="${escapeHtml(p.key)}"
            aria-label="${conferma ? "Conferma disinstallazione" : "Disinstalla dal Marketplace"}">
            <ha-icon icon="mdi:package-variant-remove"></ha-icon>${conferma ? "Confermi disinstallazione?" : "Disinstalla"}
          </button>`);
        if (!guidate) {
          parti.push(`
          <button class="azione" data-azione="apri-marketplace"
            data-repository="${escapeHtml(p.marketplace_repository)}">
            <ha-icon icon="mdi:store-outline"></ha-icon>Apri nel Marketplace
          </button>`);
        }
      }
      parti.push(`
        <button class="azione" data-azione="ignora" data-giorni="30"
          data-key="${escapeHtml(p.key)}">
          <ha-icon icon="mdi:eye-off-outline"></ha-icon>Ignora 30 giorni
        </button>
        <button class="azione" data-azione="ignora" data-giorni="0"
          data-key="${escapeHtml(p.key)}">
          <ha-icon icon="mdi:eye-off-outline"></ha-icon>Ignora sempre
        </button>`);
    }
    return parti.length
      ? `<div class="card-actions">${parti.join("")}</div>`
      : "";
  }

  _cardProblema(p, ignorato = false) {
    const tipo = TIPI[p.tipo] || { label: p.tipo, icon: "mdi:alert-circle-outline", suggerimento: "" };
    const grav = GRAVITA[p.gravita] || GRAVITA.bassa;
    const quando = daQuando(p.da_quando);
    const entita = p.entita?.length ? p.entita : [p.entity_id];
    const elencoEntita =
      entita.length > 1
        ? `<details class="entita-list">
             <summary>${entita.length} entità coinvolte</summary>
             <div>${entita.map((e) => `<code>${escapeHtml(e)}</code>`).join("")}</div>
           </details>`
        : `<code class="entity">${escapeHtml(p.entity_id)}</code>`;
    const ignoratoTxt = ignorato
      ? p.ignorato_fino
        ? `Ignorato fino al ${dataLunga(p.ignorato_fino)}`
        : "Ignorato per sempre"
      : "";
    const coloreBordo = ignorato
      ? "#7D838A"
      : grav.color;
    return `
      <article class="card ${ignorato ? "ignorata" : ""}" style="--grav:${coloreBordo}">
        <div class="card-head">
          <span class="card-icon"><ha-icon icon="${tipo.icon}"></ha-icon></span>
          <h3>${escapeHtml(p.nome)}</h3>
          <span class="badge">${ignorato ? "Ignorato" : grav.label}</span>
        </div>
        <p class="detail">${escapeHtml(p.dettaglio)}</p>
        ${this._guidaCard(p, tipo, ignorato)}
        ${
          ignoratoTxt
            ? `<p class="ignorato-fino"><ha-icon icon="mdi:eye-off-outline"></ha-icon>${escapeHtml(ignoratoTxt)}</p>`
            : ""
        }
        <div class="card-foot">
          ${elencoEntita}
          ${quando ? `<span class="quando"><ha-icon icon="mdi:clock-outline"></ha-icon>${quando}</span>` : ""}
        </div>
        ${this._azioniCard(p, ignorato)}
      </article>`;
  }

  _guidaCard(p, tipo, ignorato) {
    const guida = p.guidance;
    if (!guida) {
      // Backend precedente: suggerimento storico per tipo.
      return !ignorato && tipo.suggerimento
        ? `<p class="tip"><ha-icon icon="mdi:lightbulb-outline"></ha-icon><span>${escapeHtml(tipo.suggerimento)}</span></p>`
        : "";
    }
    const riga = (etichetta, testo) => testo
      ? `<div class="guida-riga"><span class="guida-label">${etichetta}</span>
         <span>${escapeHtml(testo)}</span></div>` : "";
    const passi = !ignorato && Array.isArray(guida.steps) && guida.steps.length
      ? `<div class="guida-riga"><span class="guida-label">Cosa fare</span>
         <ol class="guida-passi">${guida.steps.map(
           (passo) => `<li>${escapeHtml(passo)}</li>`).join("")}</ol></div>`
      : "";
    const verifica = !ignorato && p.verify?.description
      ? `<p class="guida-verifica"><ha-icon icon="mdi:check-circle-outline"></ha-icon>
         <span><strong>${escapeHtml(p.verify.label || "Verifica dopo l'azione")}:</strong>
         ${escapeHtml(p.verify.description)}</span></p>`
      : "";
    const esito = this._esiti.get(p.key);
    const esitoHtml = esito
      ? `<p class="guida-esito ${esito.ok ? "ok" : "warn"}" role="status">
         <ha-icon icon="${esito.ok ? "mdi:check-circle-outline" : "mdi:alert-circle-outline"}"></ha-icon>
         <span>${escapeHtml(esito.testo)}</span></p>`
      : "";
    return `<div class="guida">
      ${guida.summary ? `<p class="guida-summary">${escapeHtml(guida.summary)}</p>` : ""}
      ${riga("Impatto", guida.impact)}
      ${riga("Possibile causa", guida.likely_cause)}
      ${passi}
      ${verifica}
      ${esitoHtml}
    </div>`;
  }

  _sezioneIgnorati() {
    const ignorati = this._ignorati || [];
    if (!ignorati.length) return "";
    const aperta = this._ignoratiAperti;
    return `
      <section class="sezione sezione-ignorati">
        <button class="sezione-head" data-ignorati aria-expanded="${aperta}">
          <ha-icon icon="mdi:eye-off-outline"></ha-icon>
          <span class="sezione-label">Ignorati</span>
          <span class="count neutro">${ignorati.length}</span>
          <ha-icon class="chevron ${aperta ? "su" : ""}" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${
          aperta
            ? `<p class="ignorati-nota">Questi problemi non contano nel punteggio finché restano ignorati.</p>
               <div class="grid">${ignorati.map((p) => this._cardProblema(p, true)).join("")}</div>`
            : ""
        }
      </section>`;
  }

  _renderSetupHealth(sensor) {
    const elSetup = this.shadowRoot.querySelector("#setup");
    const elSalute = this.shadowRoot.querySelector("#salute");
    if (!elSetup || !elSalute) return;
    const checklist = sensor?.attributes?.setup_checklist;
    const health = sensor?.attributes?.health_check;
    if (!Array.isArray(checklist) && !health) {
      elSetup.innerHTML = ""; elSalute.innerHTML = ""; return;
    }
    const iconaStato = {
      ok: ["mdi:check-circle", "#34D399", "OK"],
      da_configurare: ["mdi:alert-circle", "#FBBF24", "Da configurare"],
      non_verificabile: ["mdi:help-circle", "#7D838A", "Non verificabile"],
    };
    let html = "";
    let htmlSalute = "";
    if (Array.isArray(checklist) && checklist.length) {
      const daFare = checklist.filter((v) => v.stato === "da_configurare").length;
      html += `<section class="sezione">
        <div class="sezione-head statica"><ha-icon icon="mdi:clipboard-check-outline"></ha-icon>
          <span class="sezione-label">Setup guidato</span>
          <span class="count">${daFare} da configurare</span></div>
        <div class="grid">${checklist.map((v) => {
          const [icon, color, label] = iconaStato[v.stato] || iconaStato.non_verificabile;
          return `<article class="card setup-card">
            <div class="setup-head"><ha-icon icon="${icon}" style="color:${color}"></ha-icon>
              <strong>${escapeHtml(v.titolo)}</strong>
              <span class="stato-chip" style="color:${color};border-color:${color}">${label}</span></div>
            <p>${escapeHtml(v.dettaglio)}</p>
            ${v.stato === "da_configurare" && v.azione ? `<p class="azione">${escapeHtml(v.azione)}</p>` : ""}
          </article>`;
        }).join("")}</div></section>`;
    }
    // Health non eseguito/disattivato: sezioni vuote, nessuna sezione
    // (niente falso "Tutto ok" allo startup o a controllo spento).
    if (health && health.sezioni && Object.keys(health.sezioni).length) {
      const sez = health.sezioni;
      const righe = [];
      for (const c of sez.entita_critiche_unavailable || [])
        righe.push(["mdi:wifi-off", "#F87171", `Critica non disponibile: ${c.nome}`, c.entity_id]);
      for (const c of sez.componenti_non_caricati || [])
        righe.push(["mdi:puzzle-alert-outline", "#FBBF24", `Non caricato: ${c.titolo || c.domain}`, c.stato || "stato non caricato"]);
      for (const d of sez.riferimenti_dashboard_rotti || [])
        righe.push(["mdi:link-variant-off", "#FBBF24", `Dashboard ${d.dashboard}: riferimenti rotti`, (d.entita || []).join(", ")]);
      for (const v of sez.versioni_frontend || [])
        if (!v.allineate)
          righe.push(["mdi:layers-off-outline", "#FBBF24", `Versioni non allineate: ${v.nome}`,
            Object.entries(v.versioni || {}).map(([k, val]) => `${k}=${val}`).join(" · ") +
              " — il telefono può servire la card vecchia dalla cache."]);
      htmlSalute += `<section class="sezione">
        <div class="sezione-head statica"><ha-icon icon="mdi:heart-pulse"></ha-icon>
          <span class="sezione-label">Health check post-aggiornamento</span>
          <span class="count">${health.ok ? "Tutto ok" : `${health.problemi} ${health.problemi === 1 ? "problema" : "problemi"}`}</span></div>
        ${righe.length ? `<div class="grid">${righe.map(([icon, color, titolo, dettaglio]) => `
          <article class="card setup-card">
            <div class="setup-head"><ha-icon icon="${icon}" style="color:${color}"></ha-icon>
              <strong>${escapeHtml(titolo)}</strong></div>
            <p>${escapeHtml(dettaglio)}</p></article>`).join("")}</div>`
          : `<p class="sub">Entità critiche, componenti, dashboard e versioni card: nessun problema rilevato.</p>`}
        ${(health.limiti || []).map((l) => `<p class="sub">Limite: ${escapeHtml(l)}</p>`).join("")}
      </section>`;
    }
    elSetup.innerHTML = html || `<div class="empty"><h2>Setup non disponibile</h2>
      <p>La checklist non è ancora stata calcolata o è disattivata.</p></div>`;
    elSalute.innerHTML = htmlSalute || `<div class="empty"><h2>Salute non disponibile</h2>
      <p>L'health check non è ancora stato eseguito o è disattivato.</p></div>`;
  }

  _renderContenuto() {
    const el = this.shadowRoot.querySelector("#contenuto");
    if (!el) return;
    if (!this._sensor()) {
      el.innerHTML = "";
      return;
    }
    const problemi = this._problemi || [];
    const avviso = this._avviso
      ? `<div class="avviso ${this._avvisoTipo === "successo" ? "successo" : ""}"
          role="${this._avvisoTipo === "successo" ? "status" : "alert"}">
          <ha-icon icon="${this._avvisoTipo === "successo" ? "mdi:check-circle-outline" : "mdi:alert-circle-outline"}"></ha-icon>${escapeHtml(this._avviso)}</div>`
      : "";
    let corpo;
    if (!problemi.length) {
      corpo = `
        <div class="empty">
          <span class="empty-icon"><ha-icon icon="mdi:check-circle-outline"></ha-icon></span>
          <h2>Tutto a posto</h2>
          <p>Nessun problema rilevato: dispositivi raggiungibili, batterie
             cariche e automazioni in forma. Il dottore torna a controllare
             tra poco.</p>
        </div>`;
    } else {
      const filtrati = this._filtrati(problemi);
      if (!filtrati.length) {
        corpo = `
          <div class="empty">
            <span class="empty-icon neutral"><ha-icon icon="mdi:filter-off-outline"></ha-icon></span>
            <h2>Nessun risultato</h2>
            <p>Nessun problema corrisponde ai filtri attivi.</p>
            <button class="reset" data-reset>Mostra tutti i problemi</button>
          </div>`;
      } else {
        const perTipo = {};
        for (const p of filtrati) (perTipo[p.tipo] = perTipo[p.tipo] || []).push(p);
        const tipiPresenti = [
          ...ORDINE_TIPI.filter((tipo) => perTipo[tipo]?.length),
          ...Object.keys(perTipo).filter((tipo) => !TIPI[tipo]),
        ];
        corpo = tipiPresenti
          .map((tipo) => {
            const aperta = this._sezioneAperta(tipo);
            const info = TIPI[tipo] || { label: tipo, icon: "mdi:alert-circle-outline" };
            return `
            <section class="sezione">
              <button class="sezione-head" data-sezione="${escapeHtml(tipo)}" aria-expanded="${aperta}">
                <ha-icon icon="${info.icon}"></ha-icon>
                <span class="sezione-label">${escapeHtml(info.label)}</span>
                <span class="count">${perTipo[tipo].length}</span>
                <ha-icon class="chevron ${aperta ? "su" : ""}" icon="mdi:chevron-down"></ha-icon>
              </button>
              ${
                aperta
                  ? `<div class="grid">${perTipo[tipo].map((p) => this._cardProblema(p)).join("")}</div>`
                  : ""
              }
            </section>`;
          })
          .join("");
      }
    }
    el.innerHTML = avviso + corpo + this._sezioneIgnorati();
  }

  static _css() {
    return `
      :host { display: block; min-height: 100%; color-scheme: dark;
        background: #101112;
        color: #F5F5F5;
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
      * { box-sizing: border-box; }
      button { font: inherit; cursor: pointer; color: inherit; }
      .page { max-width: 1080px; margin: 0 auto; padding: 20px 20px 40px; }

      .topbar { display: flex; align-items: center; gap: 12px;
        padding: 2px 2px 14px; }
      .logo-tile { width: 52px; height: 52px; flex: 0 0 auto;
        border-radius: 15px; background: #f4f6f8; display: flex;
        align-items: center; justify-content: center;
        box-shadow: 0 6px 18px rgba(0,0,0,.35); }
      .logo-tile svg { display: block; }
      .top-title { font-size: 25px; font-weight: 700; letter-spacing: .01em; }
      .menu-btn { --mdc-icon-button-size: 44px; }
      .menu-fallback { display: none; align-items: center;
        justify-content: center; width: 44px; height: 44px;
        background: none; border: none; border-radius: 50%;
        color: #F5F5F5; --mdc-icon-size: 24px; }
      .menu-fallback:active { background: rgba(255,255,255,.09); }
      .topbar.narrow .menu-fallback { display: inline-flex; }

      .hero { display: flex; align-items: center; gap: 20px; flex-wrap: wrap;
        background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09); border-radius: 18px;
        padding: 20px 24px; }
      .ring { position: relative; width: 84px; height: 84px; flex: 0 0 auto; }
      .ring-num { position: absolute; inset: 0; display: flex;
        align-items: center; justify-content: center;
        font-size: 28px; font-weight: 700; }
      .hero-texts { flex: 1 1 200px; min-width: 0; }
      .frase { margin: 0; font-size: 25px; line-height: 1.2; font-weight: 700; }
      .sub { margin: 4px 0 0; font-size: 14px; color: #A8ADB3; }
      .controllo { display: inline-flex; align-items: center; gap: 8px;
        background: linear-gradient(120deg,#1F4E5F,#2F4F74 55%,#4B3F6E); color: #fff;
        border: none; border-radius: 14px; padding: 9px 16px; font-weight: 600; }
      .controllo ha-icon { --mdc-icon-size: 18px; }
      .controllo:hover { filter: brightness(1.08); }

      .storico { flex: 0 1 270px; min-width: 210px; }
      .storico-titolo { font-size: 11.5px; font-weight: 700;
        text-transform: uppercase; letter-spacing: .05em;
        color: #A8ADB3; margin-bottom: 4px; }
      .storico svg { display: block; width: 100%; height: auto; }
      .storico-date { display: flex; justify-content: space-between; gap: 8px;
        font-size: 11.5px; color: #A8ADB3; margin-top: 2px; }
      .storico-vuoto { margin: 6px 0 0; font-size: 13px; line-height: 1.45;
        color: #A8ADB3; }

      .schede { display: flex; gap: 8px; margin-top: 16px; overflow-x: auto;
        padding-bottom: 4px; }
      .scheda { display: inline-flex; align-items: center; gap: 7px;
        flex: 0 0 auto; background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09); border-radius: 999px;
        padding: 8px 14px; font-weight: 600; color: #A8ADB3; }
      .scheda ha-icon { --mdc-icon-size: 19px; }
      .scheda.attiva { background: #F5F5F5; border-color: #F5F5F5;
        color: #111; }
      .scheda-badge { background: color-mix(in srgb, currentColor 18%, transparent);
        border-radius: 11px; padding: 0 8px; font-size: 12px; font-weight: 700; }
      [data-pane][hidden] { display: none; }
      .sistema-gauges { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
      .sistema-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 22px;
        align-items: start; }
      .sistema-card { --grav: rgba(255,255,255,.09); border-radius: 18px; padding: 16px; }
      .gauge-card { text-align: center; }
      .gauge-valore { font-size: 24px; font-weight: 700; margin-top: -34px; }
      .gauge-vuoto { font-size: 30px; font-weight: 700; padding: 18px 0 4px;
        color: #A8ADB3; }
      .gauge-nome { font-size: 14px; font-weight: 600; color: #A8ADB3; }
      .gauge-stato { font-size: 12.5px; font-weight: 700; margin-top: 2px; }
      .gauge-stato.neutro { color: #A8ADB3; }
      .sistema-rows { list-style: none; margin: 0; padding: 0; }
      .sistema-rows li { display: flex; justify-content: space-between; gap: 14px;
        padding: 9px 2px; border-bottom: 1px solid rgba(255,255,255,.09); font-size: 14px; }
      .sistema-rows li:last-child { border-bottom: none; }
      .sistema-rows span { color: #A8ADB3; }
      .sistema-graph { display: block; width: 100%; height: auto; }
      .sistema-legenda { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 6px;
        font-size: 12.5px; color: #A8ADB3; }
      .sistema-legenda i { display: inline-block; width: 14px; height: 3px;
        vertical-align: middle; margin-right: 5px; }

      .categorie { display: grid; grid-template-columns: repeat(5, 1fr);
        gap: 12px; margin-top: 16px; }
      .cat { display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
        background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09); border-radius: 18px;
        padding: 14px 16px; text-align: left; transition: border-color .15s; }
      .cat:hover { border-color: #4A7D8F; }
      .cat.attiva { border-color: rgba(111,168,187,.55);
        background: #1E2A30; }
      .cat.vuota { opacity: .55; }
      .cat-icon { display: inline-flex; border-radius: 50%; padding: 8px;
        --mdc-icon-size: 24px; }
      .cat-num { font-size: 30px; font-weight: 700; line-height: 1.1; margin-top: 6px; }
      .cat-label { font-size: 14px; color: #A8ADB3; font-weight: 600; }

      .toolbar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
        justify-content: space-between; margin: 20px 0 4px; }
      .chips { display: flex; flex-wrap: wrap; gap: 8px; }
      .chip { display: inline-flex; align-items: center; gap: 7px;
        background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09); border-radius: 999px;
        padding: 7px 14px; font-size: 14px; font-weight: 600; }
      .chip .dot { width: 9px; height: 9px; border-radius: 50%; }
      .chip.attiva { background: #F5F5F5;
        color: #111; border-color: #F5F5F5; }
      .search { display: flex; align-items: center; gap: 8px; flex: 0 1 320px;
        background: #141516;
        border: 1px solid rgba(255,255,255,.09); border-radius: 12px;
        padding: 7px 14px; color: #A8ADB3; }
      .search ha-icon { --mdc-icon-size: 20px; flex: 0 0 auto; }
      .search:focus-within { border-color: #4A7D8F; }
      .search input { border: none; outline: none; background: transparent;
        color: #F5F5F5; font: inherit; font-size: 14px;
        width: 100%; min-width: 0; }

      .avviso { display: flex; align-items: center; gap: 8px; margin-top: 16px;
        padding: 10px 14px; border-radius: 14px; font-size: 14px; font-weight: 600;
        color: #F87171;
        background: color-mix(in srgb, #F87171 12%, transparent);
        border: 1px solid color-mix(in srgb, #F87171 40%, transparent); }
      .avviso ha-icon { --mdc-icon-size: 19px; flex: 0 0 auto; }
      .avviso.successo { color: #34D399;
        background: color-mix(in srgb, #34D399 12%, transparent);
        border-color: color-mix(in srgb, #34D399 40%, transparent); }
      .controllo:disabled { opacity: .65; cursor: default; }

      .guida { display: flex; flex-direction: column; gap: 6px;
        background: #141516; border: 1px solid rgba(255,255,255,.09);
        border-radius: 12px; padding: 10px 12px; }
      .guida-summary { margin: 0; font-size: 13.5px; line-height: 1.45; }
      .guida-riga { display: flex; gap: 8px; font-size: 13px;
        line-height: 1.45; color: #A8ADB3; }
      .guida-label { flex: 0 0 104px; font-weight: 700; color: #F5F5F5; }
      .guida-passi { margin: 0; padding-left: 18px; }
      .guida-passi li { margin: 2px 0; }
      .guida-verifica, .guida-esito { margin: 2px 0 0; display: flex;
        gap: 7px; font-size: 13px; line-height: 1.45; color: #A8ADB3; }
      .guida-verifica ha-icon, .guida-esito ha-icon {
        --mdc-icon-size: 16px; flex: 0 0 auto; margin-top: 1px; }
      .guida-verifica ha-icon { color: #6FA8BB; }
      .guida-esito.warn { color: #FBBF24; font-weight: 600; }
      .guida-esito.ok { color: #34D399; font-weight: 600; }
      @media (max-width: 760px) {
        .guida-riga { flex-direction: column; gap: 2px; }
        .guida-label { flex: none; }
      }

      .sezione { margin-top: 22px; }
      .sezione-head.statica { cursor: default; }
      /* Card setup/health come nel render: raggio 16, bordo uniforme
         (niente accento sinistro di gravità delle card problema). */
      .setup-card { --grav: rgba(255,255,255,.09); border-radius: 18px;
        padding: 16px; }
      .setup-card p { margin: 6px 0 0; font-size: 14px;
        color: #A8ADB3; line-height: 1.45; }
      .setup-head { display: flex; align-items: center; gap: 8px; }
      .setup-head strong { flex: 1; min-width: 0; }
      .stato-chip { border: 1px solid; border-radius: 999px;
        padding: 2px 9px; font-size: 12px; font-weight: 700;
        white-space: nowrap; }
      .setup-card .azione { font-weight: 600;
        color: #F5F5F5; }
      .sezione-head { display: flex; align-items: center; gap: 10px; width: 100%;
        background: none; border: none; padding: 6px 2px; text-align: left;
        font-size: 17px; font-weight: 700; }
      .sezione-head ha-icon { --mdc-icon-size: 22px; color: #A8ADB3; }
      .sezione-label { flex: 1; }
      .count { background: #F5F5F5;
        color: #111; border-radius: 999px;
        padding: 1px 10px; font-size: 13px; font-weight: 700; }
      .count.neutro { background: #232527; color: #A8ADB3; }
      .chevron { transition: transform .15s; }
      .chevron.su { transform: rotate(180deg); }
      .sezione-ignorati { margin-top: 30px; }
      .ignorati-nota { margin: 2px 2px 12px; font-size: 13px;
        color: #A8ADB3; }

      .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
      .card { background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09);
        border-left: 4px solid var(--grav); border-radius: 18px;
        padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }
      .card.ignorata { opacity: .62; }
      .card-head { display: flex; align-items: center; gap: 10px; }
      .card-icon { display: inline-flex; border-radius: 50%; padding: 7px;
        color: var(--grav); flex: 0 0 auto; --mdc-icon-size: 20px;
        background: color-mix(in srgb, var(--grav) 14%, transparent); }
      .card h3 { margin: 0; font-size: 16px; font-weight: 700; flex: 1;
        min-width: 0; overflow-wrap: anywhere; }
      .badge { flex: 0 0 auto; font-size: 11px; font-weight: 700;
        text-transform: uppercase; letter-spacing: .04em; color: var(--grav);
        background: color-mix(in srgb, var(--grav) 14%, transparent);
        border: 1px solid color-mix(in srgb, var(--grav) 35%, transparent);
        border-radius: 999px; padding: 3px 9px; }
      .detail { margin: 0; font-size: 14px; line-height: 1.45; }
      .tip { margin: 0; display: flex; gap: 8px; font-size: 13px;
        line-height: 1.45; color: #A8ADB3; }
      .tip ha-icon { --mdc-icon-size: 17px; flex: 0 0 auto; margin-top: 1px;
        color: #FBBF24; }
      .ignorato-fino { margin: 0; display: flex; align-items: center; gap: 6px;
        font-size: 13px; font-weight: 600; color: #A8ADB3; }
      .ignorato-fino ha-icon { --mdc-icon-size: 16px; }
      .card-foot { margin-top: auto; display: flex; flex-wrap: wrap; gap: 8px;
        align-items: center; justify-content: space-between; }
      code.entity, .entita-list code { font-size: 11.5px;
        color: #A8ADB3; overflow-wrap: anywhere; }
      .quando { display: inline-flex; align-items: center; gap: 4px;
        font-size: 12.5px; font-weight: 600; color: #A8ADB3; }
      .quando ha-icon { --mdc-icon-size: 15px; }
      .entita-list summary { font-size: 12.5px; font-weight: 600;
        color: #6FA8BB; cursor: pointer; }
      .entita-list div { display: flex; flex-direction: column; gap: 2px;
        margin-top: 6px; }

      .card-actions { display: flex; flex-wrap: wrap; gap: 6px;
        border-top: 1px solid rgba(255,255,255,.09); padding-top: 10px; }
      .azione { display: inline-flex; align-items: center; gap: 5px;
        background: #232527; border: 1px solid rgba(255,255,255,.09);
        border-radius: 999px; padding: 5px 11px;
        font-size: 12.5px; font-weight: 600;
        color: #A8ADB3; transition: border-color .15s, color .15s; }
      .azione ha-icon { --mdc-icon-size: 15px; }
      .azione:hover { border-color: #4A7D8F; color: #F5F5F5; }
      .azione.primaria { background: #232527;
        border-color: rgba(255,255,255,.09); color: #F5F5F5; }
      .azione.primaria:hover { border-color: #4A7D8F; color: #F5F5F5; }
      .azione.conferma { background: rgba(248,113,113,.14);
        border-color: rgba(248,113,113,.55); color: #FCA5A5; }
      .azione.conferma:hover { color: #FCA5A5; border-color: rgba(248,113,113,.55); }
      .azione-stato { display: inline-flex; align-items: center; gap: 5px;
        font-size: 12.5px; font-weight: 600; font-style: italic;
        color: #A8ADB3; padding: 5px 2px; }
      .azione-stato ha-icon { --mdc-icon-size: 15px; }

      .empty { text-align: center; padding: 56px 20px;
        background: #1B1C1E;
        border: 1px solid rgba(255,255,255,.09); border-radius: 18px;
        margin-top: 20px; }
      .empty-icon { --mdc-icon-size: 64px; color: #34D399; }
      .empty-icon.neutral { color: #7D838A; }
      .empty h2 { margin: 12px 0 6px; font-size: 20px; }
      .empty p { margin: 0 auto; max-width: 440px; font-size: 14px;
        line-height: 1.5; color: #A8ADB3; }
      .reset { margin-top: 16px; background: linear-gradient(120deg,#1F4E5F,#2F4F74 55%,#4B3F6E);
        color: #fff; border: none;
        border-radius: 14px; padding: 9px 18px; font-weight: 600; }

      @media (max-width: 980px) {
        .categorie { grid-template-columns: repeat(3, 1fr); }
        .sistema-gauges { grid-template-columns: repeat(2, 1fr); }
        .sistema-grid { grid-template-columns: 1fr; }
      }
      @media (max-width: 760px) {
        .page { padding: 14px 12px 32px; }
        .categorie { grid-template-columns: repeat(2, 1fr); }
        .categorie .cat:last-child { grid-column: span 2; }
        .grid { grid-template-columns: 1fr; }
        .search { flex: 1 1 100%; }
        .storico { flex: 1 1 100%; }
        .controllo { width: 100%; justify-content: center; }
      }
    `;
  }
}

const PANEL_TAG = "home-doctor-panel-0-11-0";
if (!customElements.get(PANEL_TAG))
  customElements.define(PANEL_TAG, HomeDoctorPanel);
