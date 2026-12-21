// Home Doctor Card v0.10.4 — riepilogo salute casa per le dashboard.
// Configurazione:
//   type: custom:home-doctor-card
//   entity: sensor.home_doctor_problemi   # opzionale
//   title: Home Doctor                    # opzionale
// Senza entity trova da sola il sensore dell'integrazione (nome
// predefinito, suffisso o attributi). Toccarla apre il pannello.

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function punteggioSalute(problemi) {
  const c = { alta: 0, media: 0, bassa: 0 };
  for (const p of problemi) if (p.gravita in c) c[p.gravita] += 1;
  const penalita =
    Math.min(c.alta * 10, 40) +
    Math.min(c.media * 4, 24) +
    Math.min(c.bassa * 1, 16);
  return Math.max(0, 100 - penalita);
}

// Stesse categorie del pannello: i problemi ignorati sono già esclusi
// dall'attributo "problemi", quindi non contano nemmeno qui.
const CATEGORIE_CARD = [
  { label: "Offline", icon: "mdi:wifi-off", tipi: ["unavailable", "unknown"] },
  {
    label: "Batterie",
    icon: "mdi:battery-alert-variant-outline",
    tipi: ["battery_low", "battery_draining"],
  },
  {
    label: "Automazioni",
    icon: "mdi:robot-off-outline",
    tipi: [
      "automation_unavailable",
      "broken_reference",
      "automation_never_run",
      "automation_stale",
    ],
  },
  {
    label: "Sistema",
    icon: "mdi:cog-outline",
    tipi: ["setup_incompleto", "health_check", "backup", "system_resource", "integration_error", "integration_unused", "marketplace_unused", "update_pending"],
  },
  { label: "Fantasmi", icon: "mdi:ghost-outline", tipi: ["ghost"] },
];

class HomeDoctorCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._lastRender = "";
  }

  static getConfigElement() {
    return document.createElement("home-doctor-card-editor");
  }

  // Stub minimo: senza entity la card trova da sola il sensore problemi.
  static getStubConfig() {
    return { title: "Home Doctor" };
  }

  setConfig(config) {
    this._config = { title: "Home Doctor", ...config };
    this._lastRender = "";
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 3;
  }

  _sensor() {
    const states = this._hass?.states || {};
    if (this._config.entity && states[this._config.entity]) {
      return states[this._config.entity];
    }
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

  _render() {
    if (!this._hass) return;
    const sensor = this._sensor();
    const problemi = sensor?.attributes?.problemi || [];
    const totale = problemi.length;
    const punteggio = sensor
      ? (sensor.attributes.punteggio_salute ?? punteggioSalute(problemi))
      : null;
    const colore =
      punteggio === null
        ? "var(--disabled-text-color, #9e9e9e)"
        : punteggio >= 90
          ? "var(--success-color, #43a047)"
          : punteggio >= 60
            ? "var(--warning-color, #ffa600)"
            : "var(--error-color, #db4437)";
    const frase = !sensor
      ? "Sensore non trovato"
      : totale === 0 || punteggio >= 90
        ? "La casa sta bene"
        : punteggio >= 60
          ? "Qualche cosa da sistemare"
          : "Intervento consigliato";
    const raggio = 26;
    const circonferenza = 2 * Math.PI * raggio;
    const arco = ((punteggio ?? 0) / 100) * circonferenza;
    const categorie = CATEGORIE_CARD.map((cat) => {
      const n = problemi.filter((p) => cat.tipi.includes(p.tipo)).length;
      return `
        <div class="cat ${n === 0 ? "vuota" : ""}">
          <ha-icon icon="${cat.icon}"></ha-icon>
          <span class="cat-num">${n}</span>
          <span class="cat-label">${cat.label}</span>
        </div>`;
    }).join("");
    const html = `
      <style>
        ha-card { padding: 16px; cursor: pointer; }
        .head { display: flex; align-items: center; gap: 16px; }
        .ring { position: relative; width: 64px; height: 64px; flex: 0 0 auto; }
        .ring-num { position: absolute; inset: 0; display: flex;
          align-items: center; justify-content: center;
          font-size: 21px; font-weight: 700; }
        .texts { min-width: 0; flex: 1; }
        .title { font-size: 15px; font-weight: 700;
          color: var(--primary-text-color); }
        .frase { font-size: 15px; font-weight: 600; }
        .sub { font-size: 13px; color: var(--secondary-text-color); }
        .categorie { display: grid;
          grid-template-columns: repeat(auto-fit, minmax(62px, 1fr));
          gap: 8px; margin-top: 14px; }
        .cat { display: flex; flex-direction: column; align-items: center;
          gap: 1px; padding: 10px 4px; border-radius: 12px;
          background: var(--secondary-background-color, rgba(127,127,127,.08));
          color: var(--primary-text-color); }
        .cat ha-icon { --mdc-icon-size: 22px; color: var(--secondary-text-color); }
        .cat-num { font-size: 19px; font-weight: 700; line-height: 1.15; }
        .cat-label { font-size: 11.5px; font-weight: 600; text-align: center;
          overflow-wrap: anywhere; color: var(--secondary-text-color); }
        .cat.vuota { opacity: .5; }
      </style>
      <ha-card>
        <div class="head">
          <div class="ring">
            <svg viewBox="0 0 64 64" width="64" height="64">
              <circle cx="32" cy="32" r="${raggio}" fill="none"
                stroke="var(--divider-color)" stroke-width="6"></circle>
              <circle cx="32" cy="32" r="${raggio}" fill="none"
                stroke="${colore}" stroke-width="6" stroke-linecap="round"
                stroke-dasharray="${arco.toFixed(1)} ${circonferenza.toFixed(1)}"
                transform="rotate(-90 32 32)"></circle>
            </svg>
            <div class="ring-num" style="color:${colore}">${punteggio ?? "–"}</div>
          </div>
          <div class="texts">
            <div class="title">${escapeHtml(this._config.title)}</div>
            <div class="frase" style="color:${colore}">${frase}</div>
            <div class="sub">${
              !sensor
                ? "Verifica la configurazione"
                : totale === 0
                  ? "Nessun problema rilevato"
                  : `${totale} ${totale === 1 ? "problema" : "problemi"} · tocca per i dettagli`
            }</div>
          </div>
        </div>
        ${sensor ? `<div class="categorie">${categorie}</div>` : ""}
      </ha-card>
    `;
    if (html !== this._lastRender) {
      this._lastRender = html;
      this.shadowRoot.innerHTML = html;
      this.shadowRoot.querySelector("ha-card")?.addEventListener("click", () => {
        history.pushState(null, "", "/home-doctor");
        window.dispatchEvent(new Event("location-changed"));
      });
    }
  }
}

// Editor visivo (getConfigElement): opzioni reali della card via ha-form.
// Chiavi non gestite (es. type, grid_options, chiavi future/YAML) sono
// preservate; valori vuoti o uguali al default vengono rimossi dalla
// configurazione, cosi' resta pulita e il default continua ad applicarsi.
const HD_EDITOR_SCHEMA = [
  { name: "title", label: "Titolo", default: "Home Doctor",
    selector: { text: {} } },
  { name: "entity",
    label: "Sensore problemi (vuoto = trovato automaticamente)",
    selector: { entity: { domain: "sensor" } } },
];
function hdEditorData(config) {
  const data = { ...(config || {}) };
  for (const f of HD_EDITOR_SCHEMA)
    if (data[f.name] === undefined && f.default !== undefined)
      data[f.name] = f.default;
  return data;
}
function hdCleanConfig(config, value) {
  const out = { ...(config || {}) };
  for (const f of HD_EDITOR_SCHEMA) {
    let v = value ? value[f.name] : undefined;
    if (v === "" || v === null || v === undefined) { delete out[f.name]; continue; }
    if (f.selector && f.selector.number) v = Number(v);
    if (f.default !== undefined && v === f.default) { delete out[f.name]; continue; }
    out[f.name] = v;
  }
  return out;
}
class HomeDoctorCardEditor extends HTMLElement {
  setConfig(config) {
    const next = { ...(config || {}) };
    // Lovelace richiama setConfig con la config appena emessa da noi:
    // non ricostruire il form (perderebbe il focus).
    if (this._rendered &&
        JSON.stringify(next) === JSON.stringify(this._config)) return;
    this._config = next;
    this._render();
  }
  set hass(hass) {
    this._hass = hass;
    const form = this.querySelector("ha-form");
    if (form) form.hass = hass;
  }
  _render() {
    this._rendered = true;
    this.innerHTML = `<div style="display:grid;gap:12px;padding:8px 0">
      <div style="color:var(--secondary-text-color);font-size:.9em">Controlli, soglie e problemi ignorati si configurano nel pannello Home Doctor, non nella card.</div>
    </div>`;
    const form = document.createElement("ha-form");
    form.hass = this._hass;
    form.data = hdEditorData(this._config);
    form.schema = HD_EDITOR_SCHEMA;
    form.computeLabel = field => field.label || field.name;
    form.addEventListener("value-changed", ev => {
      const config = hdCleanConfig(this._config, ev.detail.value);
      this._config = config;
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config }, bubbles: true, composed: true,
      }));
    });
    this.firstElementChild.appendChild(form);
  }
}
if (!customElements.get("home-doctor-card-editor"))
  customElements.define("home-doctor-card-editor", HomeDoctorCardEditor);
if (!customElements.get("home-doctor-card"))
  customElements.define("home-doctor-card", HomeDoctorCard);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "home-doctor-card"))
  window.customCards.push({
    type: "home-doctor-card",
    name: "Home Doctor",
    description:
      "Punteggio salute casa e riepilogo problemi per categoria; tocco per aprire il pannello.",
    preview: true,
  });
