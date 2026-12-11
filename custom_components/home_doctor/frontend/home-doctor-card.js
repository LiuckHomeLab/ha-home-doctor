// Home Doctor Card — riepilogo problemi per le dashboard.
// Configurazione:
//   type: custom:home-doctor-card
//   entity: sensor.home_doctor_problemi   # opzionale
//   title: Home Doctor                    # opzionale
// Senza entity usa il default e, se assente, cerca il sensore
// dell'integrazione anche con prefisso dispositivo.

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

class HomeDoctorCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._lastRender = "";
  }

  static getStubConfig() {
    return {};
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
    return 2;
  }

  _sensor() {
    const states = this._hass.states;
    if (this._config.entity && states[this._config.entity]) {
      return states[this._config.entity];
    }
    if (states["sensor.home_doctor_problemi"]) {
      return states["sensor.home_doctor_problemi"];
    }
    const found = Object.keys(states)
      .filter(
        (id) => id.startsWith("sensor.") && id.endsWith("home_doctor_problemi")
      )
      .sort();
    return found.length ? states[found[0]] : null;
  }

  _render() {
    if (!this._hass) return;
    const sensor = this._sensor();
    const problemi = sensor?.attributes?.problemi || [];
    const conteggi = sensor?.attributes?.conteggi_gravita || {};
    const totale = problemi.length;
    const main = !sensor
      ? "Sensore Home Doctor non trovato"
      : totale === 0
        ? "Nessun problema rilevato 🎉"
        : `${totale} problemi: ${conteggi.alta || 0} alta · ${
            conteggi.media || 0
          } media · ${conteggi.bassa || 0} bassa`;
    const color =
      totale === 0
        ? "var(--success-color, #4caf50)"
        : conteggi.alta
          ? "var(--error-color, #db4437)"
          : "var(--warning-color, #ffa600)";
    const html = `
      <style>
        ha-card { padding: 12px 16px; cursor: pointer; }
        .row { display: flex; align-items: center; gap: 14px; }
        .icon { --mdc-icon-size: 40px; color: ${color}; flex: 0 0 auto; }
        .title { font-size: 14px; font-weight: 700; color: var(--primary-text-color); }
        .main { font-size: 14px; color: var(--primary-text-color); }
      </style>
      <ha-card>
        <div class="row">
          <ha-icon class="icon" icon="mdi:stethoscope"></ha-icon>
          <div>
            <div class="title">${escapeHtml(this._config.title)}</div>
            <div class="main">${escapeHtml(main)}</div>
          </div>
        </div>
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

customElements.define("home-doctor-card", HomeDoctorCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "home-doctor-card",
  name: "Home Doctor",
  description:
    "Riepilogo dei problemi rilevati in casa (integrazione Home Doctor).",
  preview: false,
});
