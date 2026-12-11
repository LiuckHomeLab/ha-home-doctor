// Home Doctor Panel v0.2.1 — pannello sidebar incluso nell'integrazione.
// Punteggio salute casa, card per categoria cliccabili, filtri per
// gravità, ricerca, problemi come card leggibili raggruppate per tipo.
// Legge i problemi dal sensore dell'integrazione (attributo "problemi"),
// trovato per nome predefinito, suffisso o attributi; si aggiorna a
// ogni cambio senza perdere filtri, ricerca o sezioni aperte/chiuse.

const CATEGORIE = [
  {
    id: "offline",
    label: "Offline",
    icon: "mdi:wifi-off",
    color: "var(--error-color, #db4437)",
    tipi: ["unavailable", "unknown"],
  },
  {
    id: "batterie",
    label: "Batterie",
    icon: "mdi:battery-alert-variant-outline",
    color: "var(--warning-color, #ffa600)",
    tipi: ["battery_low"],
  },
  {
    id: "automazioni",
    label: "Automazioni",
    icon: "mdi:robot-off-outline",
    color: "var(--info-color, #039be5)",
    tipi: [
      "automation_unavailable",
      "automation_never_run",
      "automation_stale",
    ],
  },
  {
    id: "fantasmi",
    label: "Fantasmi",
    icon: "mdi:ghost-outline",
    color: "var(--disabled-text-color, #9e9e9e)",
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
  automation_unavailable: {
    label: "Automazioni non disponibili",
    icon: "mdi:robot-off-outline",
    suggerimento:
      "L'automazione non può scattare: ricaricala da Impostazioni → Automazioni o controlla gli errori nei registri.",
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
  ghost: {
    label: "Entità fantasma",
    icon: "mdi:ghost-outline",
    suggerimento:
      "Rimuovile da Impostazioni → Dispositivi e servizi → Entità: sono resti di configurazioni cancellate.",
  },
};

const ORDINE_TIPI = Object.keys(TIPI);
const GRAVITA = {
  alta: { label: "Alta", color: "var(--error-color, #db4437)" },
  media: { label: "Media", color: "var(--warning-color, #ffa600)" },
  bassa: { label: "Bassa", color: "var(--disabled-text-color, #9e9e9e)" },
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
  if (punteggio >= 90) return "var(--success-color, #43a047)";
  if (punteggio >= 60) return "var(--warning-color, #ffa600)";
  return "var(--error-color, #db4437)";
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

class HomeDoctorPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._categoria = null; // filtro categoria attivo
    this._gravita = null; // filtro gravità attivo
    this._ricerca = "";
    this._chiuse = new Set(); // tipi collassati dall'utente
    this._aperte = new Set(); // tipi aperti dall'utente (override default)
    this._signature = "";
    this._built = false;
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
    const useHaMenuButton = () => {
      if (!customElements.get("ha-menu-button")) return false;
      const btn = document.createElement("ha-menu-button");
      btn.classList.add("menu-btn");
      bar.replaceChildren(btn);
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
      bar.replaceChildren(btn);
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
    if (bar) bar.classList.toggle("visibile", this._isNarrow());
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
        <header class="hero" id="hero"></header>
        <nav class="categorie" id="categorie" aria-label="Categorie di problemi"></nav>
        <div class="toolbar" id="toolbar"></div>
        <main id="contenuto"></main>
      </div>`;
    this._built = true;
    this._buildMenu();

    this.shadowRoot.addEventListener("click", (ev) => {
      const cat = ev.target.closest("[data-categoria]");
      if (cat) {
        const id = cat.dataset.categoria;
        this._categoria = this._categoria === id ? null : id;
        this._signature = "";
        this._update();
        return;
      }
      const grav = ev.target.closest("[data-gravita]");
      if (grav) {
        const id = grav.dataset.gravita;
        this._gravita = id === "tutte" || this._gravita === id ? null : id;
        this._signature = "";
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
        this._signature = "";
        this._update();
        return;
      }
      if (ev.target.closest("[data-reset]")) {
        this._categoria = null;
        this._gravita = null;
        this._ricerca = "";
        const input = this.shadowRoot.querySelector("#ricerca");
        if (input) input.value = "";
        this._signature = "";
        this._update();
        return;
      }
      if (ev.target.closest("[data-controllo]")) {
        const button = this._buttonControllo();
        if (button) {
          this._hass.callService("button", "press", { entity_id: button });
        }
      }
    });

    this.shadowRoot.addEventListener("input", (ev) => {
      if (ev.target.id === "ricerca") {
        this._ricerca = ev.target.value.trim().toLowerCase();
        this._renderContenuto(this._problemi || []);
      }
    });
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
        const testo = `${p.nome} ${p.entity_id} ${(p.entita || []).join(" ")} ${
          p.dettaglio || ""
        }`.toLowerCase();
        if (!testo.includes(this._ricerca)) return false;
      }
      return true;
    });
  }

  _update() {
    if (!this._hass) return;
    if (!this._built) this._build();
    const sensor = this._sensor();
    const problemi = sensor?.attributes?.problemi || [];
    this._problemi = problemi;
    const signature = JSON.stringify([
      sensor?.entity_id,
      problemi,
      sensor?.attributes?.ultimo_controllo,
      this._categoria,
      this._gravita,
    ]);
    if (signature === this._signature) return;
    this._signature = signature;
    this._renderHero(sensor, problemi);
    this._renderCategorie(problemi);
    this._renderToolbar(problemi);
    this._renderContenuto(problemi);
  }

  _renderHero(sensor, problemi) {
    const el = this.shadowRoot.querySelector("#hero");
    if (!sensor) {
      el.innerHTML = `
        <div class="hero-icon"><ha-icon icon="mdi:stethoscope"></ha-icon></div>
        <div class="hero-texts">
          <h1>Home Doctor</h1>
          <p class="frase">Sensore non trovato</p>
          <p class="sub">Verifica che l'integrazione Home Doctor sia configurata.</p>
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
    el.innerHTML = `
      <div class="ring" role="img" aria-label="Punteggio salute casa ${punteggio} su 100">
        <svg viewBox="0 0 84 84" width="84" height="84">
          <circle cx="42" cy="42" r="${raggio}" fill="none"
            stroke="var(--divider-color)" stroke-width="8"></circle>
          <circle cx="42" cy="42" r="${raggio}" fill="none"
            stroke="${colore}" stroke-width="8" stroke-linecap="round"
            stroke-dasharray="${arco.toFixed(1)} ${circonferenza.toFixed(1)}"
            transform="rotate(-90 42 42)"></circle>
        </svg>
        <div class="ring-num" style="color:${colore}">${punteggio}</div>
      </div>
      <div class="hero-texts">
        <h1>Home Doctor</h1>
        <p class="frase" style="color:${colore}">${fraseSalute(punteggio, problemi.length)}</p>
        <p class="sub">${escapeHtml(riepilogo)}${ultimoTxt ? ` · ${escapeHtml(ultimoTxt)}` : ""}</p>
      </div>
      <button class="controllo" data-controllo>
        <ha-icon icon="mdi:refresh"></ha-icon><span>Controlla ora</span>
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
          value="${escapeHtml(this._ricerca)}" aria-label="Cerca tra i problemi">
      </label>`;
  }

  _cardProblema(p) {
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
    return `
      <article class="card" style="--grav:${grav.color}">
        <div class="card-head">
          <span class="card-icon"><ha-icon icon="${tipo.icon}"></ha-icon></span>
          <h3>${escapeHtml(p.nome)}</h3>
          <span class="badge">${grav.label}</span>
        </div>
        <p class="detail">${escapeHtml(p.dettaglio)}</p>
        ${
          tipo.suggerimento
            ? `<p class="tip"><ha-icon icon="mdi:lightbulb-outline"></ha-icon><span>${escapeHtml(tipo.suggerimento)}</span></p>`
            : ""
        }
        <div class="card-foot">
          ${elencoEntita}
          ${quando ? `<span class="quando"><ha-icon icon="mdi:clock-outline"></ha-icon>${quando}</span>` : ""}
        </div>
      </article>`;
  }

  _renderContenuto(problemi) {
    const el = this.shadowRoot.querySelector("#contenuto");
    if (!this._sensor()) {
      el.innerHTML = "";
      return;
    }
    if (!problemi.length) {
      el.innerHTML = `
        <div class="empty">
          <span class="empty-icon"><ha-icon icon="mdi:check-circle-outline"></ha-icon></span>
          <h2>Tutto a posto</h2>
          <p>Nessun problema rilevato: dispositivi raggiungibili, batterie
             cariche e automazioni in forma. Il dottore torna a controllare
             tra poco.</p>
        </div>`;
      return;
    }
    const filtrati = this._filtrati(problemi);
    if (!filtrati.length) {
      el.innerHTML = `
        <div class="empty">
          <span class="empty-icon neutral"><ha-icon icon="mdi:filter-off-outline"></ha-icon></span>
          <h2>Nessun risultato</h2>
          <p>Nessun problema corrisponde ai filtri attivi.</p>
          <button class="reset" data-reset>Mostra tutti i problemi</button>
        </div>`;
      return;
    }
    const perTipo = {};
    for (const p of filtrati) (perTipo[p.tipo] = perTipo[p.tipo] || []).push(p);
    el.innerHTML = ORDINE_TIPI.filter((tipo) => perTipo[tipo]?.length)
      .map((tipo) => {
        const aperta = this._sezioneAperta(tipo);
        const info = TIPI[tipo];
        return `
        <section class="sezione">
          <button class="sezione-head" data-sezione="${tipo}" aria-expanded="${aperta}">
            <ha-icon icon="${info.icon}"></ha-icon>
            <span class="sezione-label">${info.label}</span>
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

  static _css() {
    return `
      :host { display: block; min-height: 100%;
        background: var(--primary-background-color);
        color: var(--primary-text-color);
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
      * { box-sizing: border-box; }
      button { font: inherit; cursor: pointer; color: inherit; }
      .page { max-width: 1080px; margin: 0 auto; padding: 20px 20px 40px; }

      .topbar { display: none; align-items: center; margin-bottom: 10px; }
      .topbar.visibile { display: flex; }
      .menu-btn { --mdc-icon-button-size: 44px; }
      .menu-fallback { display: inline-flex; align-items: center;
        justify-content: center; width: 44px; height: 44px;
        background: none; border: none; border-radius: 50%;
        color: var(--primary-text-color); --mdc-icon-size: 24px; }
      .menu-fallback:active { background: var(--divider-color); }
      @media (max-width: 760px) {
        .topbar { display: flex; }
      }

      .hero { display: flex; align-items: center; gap: 20px; flex-wrap: wrap;
        background: var(--card-background-color);
        border: 1px solid var(--divider-color); border-radius: 16px;
        padding: 20px 24px; }
      .ring { position: relative; width: 84px; height: 84px; flex: 0 0 auto; }
      .ring-num { position: absolute; inset: 0; display: flex;
        align-items: center; justify-content: center;
        font-size: 28px; font-weight: 700; }
      .hero-icon { --mdc-icon-size: 48px; color: var(--primary-color); }
      .hero-texts { flex: 1 1 220px; min-width: 0; }
      .hero h1 { margin: 0; font-size: 24px; font-weight: 700; }
      .frase { margin: 4px 0 0; font-size: 18px; font-weight: 600; }
      .sub { margin: 4px 0 0; font-size: 14px; color: var(--secondary-text-color); }
      .controllo { display: inline-flex; align-items: center; gap: 8px;
        background: var(--primary-color); color: var(--text-primary-color, #fff);
        border: none; border-radius: 20px; padding: 9px 16px; font-weight: 600; }
      .controllo ha-icon { --mdc-icon-size: 18px; }
      .controllo:hover { filter: brightness(1.08); }

      .categorie { display: grid; grid-template-columns: repeat(4, 1fr);
        gap: 12px; margin-top: 16px; }
      .cat { display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
        background: var(--card-background-color);
        border: 2px solid var(--divider-color); border-radius: 16px;
        padding: 14px 16px; text-align: left; transition: border-color .15s; }
      .cat:hover { border-color: var(--primary-color); }
      .cat.attiva { border-color: var(--primary-color);
        box-shadow: 0 0 0 1px var(--primary-color); }
      .cat.vuota { opacity: .55; }
      .cat-icon { display: inline-flex; border-radius: 50%; padding: 8px;
        --mdc-icon-size: 24px; }
      .cat-num { font-size: 30px; font-weight: 700; line-height: 1.1; margin-top: 6px; }
      .cat-label { font-size: 14px; color: var(--secondary-text-color); font-weight: 600; }

      .toolbar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
        justify-content: space-between; margin: 20px 0 4px; }
      .chips { display: flex; flex-wrap: wrap; gap: 8px; }
      .chip { display: inline-flex; align-items: center; gap: 7px;
        background: var(--card-background-color);
        border: 1px solid var(--divider-color); border-radius: 18px;
        padding: 7px 14px; font-size: 14px; font-weight: 600; }
      .chip .dot { width: 9px; height: 9px; border-radius: 50%; }
      .chip.attiva { background: var(--primary-color);
        color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
      .search { display: flex; align-items: center; gap: 8px; flex: 0 1 320px;
        background: var(--card-background-color);
        border: 1px solid var(--divider-color); border-radius: 18px;
        padding: 7px 14px; color: var(--secondary-text-color); }
      .search ha-icon { --mdc-icon-size: 20px; flex: 0 0 auto; }
      .search input { border: none; outline: none; background: transparent;
        color: var(--primary-text-color); font: inherit; font-size: 14px;
        width: 100%; min-width: 0; }

      .sezione { margin-top: 22px; }
      .sezione-head { display: flex; align-items: center; gap: 10px; width: 100%;
        background: none; border: none; padding: 6px 2px; text-align: left;
        font-size: 17px; font-weight: 700; }
      .sezione-head ha-icon { --mdc-icon-size: 22px; color: var(--secondary-text-color); }
      .sezione-label { flex: 1; }
      .count { background: var(--primary-color);
        color: var(--text-primary-color, #fff); border-radius: 12px;
        padding: 1px 10px; font-size: 13px; font-weight: 700; }
      .chevron { transition: transform .15s; }
      .chevron.su { transform: rotate(180deg); }

      .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
      .card { background: var(--card-background-color);
        border: 1px solid var(--divider-color);
        border-left: 4px solid var(--grav); border-radius: 14px;
        padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }
      .card-head { display: flex; align-items: center; gap: 10px; }
      .card-icon { display: inline-flex; border-radius: 50%; padding: 7px;
        color: var(--grav); flex: 0 0 auto; --mdc-icon-size: 20px;
        background: color-mix(in srgb, var(--grav) 14%, transparent); }
      .card h3 { margin: 0; font-size: 16px; font-weight: 700; flex: 1;
        min-width: 0; overflow-wrap: anywhere; }
      .badge { flex: 0 0 auto; font-size: 11px; font-weight: 700;
        text-transform: uppercase; letter-spacing: .04em; color: #fff;
        background: var(--grav); border-radius: 8px; padding: 3px 8px; }
      .detail { margin: 0; font-size: 14px; line-height: 1.45; }
      .tip { margin: 0; display: flex; gap: 8px; font-size: 13px;
        line-height: 1.45; color: var(--secondary-text-color); }
      .tip ha-icon { --mdc-icon-size: 17px; flex: 0 0 auto; margin-top: 1px;
        color: var(--warning-color, #ffa600); }
      .card-foot { margin-top: auto; display: flex; flex-wrap: wrap; gap: 8px;
        align-items: center; justify-content: space-between; }
      code.entity, .entita-list code { font-size: 11.5px;
        color: var(--secondary-text-color); overflow-wrap: anywhere; }
      .quando { display: inline-flex; align-items: center; gap: 4px;
        font-size: 12.5px; font-weight: 600; color: var(--secondary-text-color); }
      .quando ha-icon { --mdc-icon-size: 15px; }
      .entita-list summary { font-size: 12.5px; font-weight: 600;
        color: var(--primary-color); cursor: pointer; }
      .entita-list div { display: flex; flex-direction: column; gap: 2px;
        margin-top: 6px; }

      .empty { text-align: center; padding: 56px 20px;
        background: var(--card-background-color);
        border: 1px solid var(--divider-color); border-radius: 16px;
        margin-top: 20px; }
      .empty-icon { --mdc-icon-size: 64px; color: var(--success-color, #43a047); }
      .empty-icon.neutral { color: var(--disabled-text-color, #9e9e9e); }
      .empty h2 { margin: 12px 0 6px; font-size: 20px; }
      .empty p { margin: 0 auto; max-width: 440px; font-size: 14px;
        line-height: 1.5; color: var(--secondary-text-color); }
      .reset { margin-top: 16px; background: var(--primary-color);
        color: var(--text-primary-color, #fff); border: none;
        border-radius: 20px; padding: 9px 18px; font-weight: 600; }

      @media (max-width: 760px) {
        .page { padding: 14px 12px 32px; }
        .categorie { grid-template-columns: repeat(2, 1fr); }
        .grid { grid-template-columns: 1fr; }
        .search { flex: 1 1 100%; }
        .controllo { width: 100%; justify-content: center; }
      }
    `;
  }
}

customElements.define("home-doctor-panel", HomeDoctorPanel);
