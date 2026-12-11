// Home Doctor Panel — pannello sidebar incluso nell'integrazione.
// Legge i problemi dal sensore sensor.home_doctor_problemi (o dal primo
// sensore con attributo "problemi" se il nome e' diverso, es. prefisso
// dispositivo nelle nuove installazioni) e si aggiorna a ogni cambio.

const TIPO_LABELS = {
  unavailable: "Entità non raggiungibili",
  unknown: "Sensori in stato sconosciuto",
  ghost: "Entità fantasma",
  battery_low: "Batterie scariche",
  automation_unavailable: "Automazioni non disponibili",
  automation_never_run: "Automazioni mai scattate",
  automation_stale: "Automazioni ferme da tempo",
};

const GRAVITA_LABELS = { alta: "Alta", media: "Media", bassa: "Bassa" };

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function tempoRelativo(iso) {
  if (!iso) return "";
  const diff = Date.now() - new Date(iso).getTime();
  const minuti = Math.floor(diff / 60000);
  if (minuti < 60) return `da ${Math.max(minuti, 1)} min`;
  const ore = Math.floor(minuti / 60);
  if (ore < 48) return `da ${ore} ore`;
  return `da ${Math.floor(ore / 24)} giorni`;
}

class HomeDoctorPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._lastRender = "";
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  set panel(panel) {
    this._panel = panel;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._render();
  }

  _sensor() {
    const states = this._hass.states;
    if (states["sensor.home_doctor_problemi"]) {
      return states["sensor.home_doctor_problemi"];
    }
    const found = Object.keys(states)
      .filter(
        (id) =>
          id.startsWith("sensor.") &&
          id.endsWith("home_doctor_problemi")
      )
      .sort();
    return found.length ? states[found[0]] : null;
  }

  _render() {
    if (!this._hass) return;
    const sensor = this._sensor();
    const problemi = sensor?.attributes?.problemi || [];
    const conteggi = sensor?.attributes?.conteggi_gravita || {};
    const ultimo = sensor?.attributes?.ultimo_controllo;

    let body;
    if (!sensor) {
      body = `<div class="empty">Sensore Home Doctor non trovato.
        Verifica che l'integrazione sia configurata.</div>`;
    } else if (!problemi.length) {
      body = `<div class="empty ok">🎉 Nessun problema rilevato.
        La casa è in salute.</div>`;
    } else {
      const perTipo = {};
      for (const p of problemi) {
        (perTipo[p.tipo] = perTipo[p.tipo] || []).push(p);
      }
      body = Object.keys(TIPO_LABELS)
        .filter((tipo) => perTipo[tipo]?.length)
        .map((tipo) => {
          const righe = perTipo[tipo]
            .map(
              (p) => `
              <div class="problem">
                <span class="chip ${escapeHtml(p.gravita)}">${escapeHtml(
                  GRAVITA_LABELS[p.gravita] || p.gravita
                )}</span>
                <div class="texts">
                  <div class="name">${escapeHtml(p.nome)}
                    <span class="entity">${escapeHtml(p.entity_id)}</span>
                  </div>
                  <div class="detail">${escapeHtml(p.dettaglio)}${
                    p.da_quando ? ` · ${tempoRelativo(p.da_quando)}` : ""
                  }</div>
                </div>
              </div>`
            )
            .join("");
          return `<section>
            <h2>${escapeHtml(TIPO_LABELS[tipo])}
              <span class="count">${perTipo[tipo].length}</span></h2>
            ${righe}
          </section>`;
        })
        .join("");
    }

    const html = `
      <style>
        :host { display: block; background: var(--primary-background-color); min-height: 100%; }
        .header {
          display: flex; align-items: center; gap: 12px;
          padding: 16px 20px 8px; color: var(--primary-text-color);
        }
        .header ha-icon { --mdc-icon-size: 36px; color: var(--primary-color); }
        .header h1 { font-size: 22px; margin: 0; }
        .summary { padding: 0 20px 12px; color: var(--secondary-text-color); font-size: 14px; }
        .content { padding: 0 20px 24px; max-width: 900px; }
        section { margin-bottom: 20px; }
        h2 { font-size: 16px; color: var(--primary-text-color); margin: 0 0 8px; }
        .count {
          background: var(--primary-color); color: var(--text-primary-color, #fff);
          border-radius: 10px; padding: 0 8px; font-size: 12px; vertical-align: middle;
        }
        .problem {
          display: flex; gap: 12px; align-items: flex-start;
          background: var(--card-background-color);
          border: 1px solid var(--divider-color);
          border-radius: 12px; padding: 12px 14px; margin-bottom: 8px;
        }
        .chip {
          flex: 0 0 auto; font-size: 11px; font-weight: 700;
          border-radius: 8px; padding: 2px 8px; color: #fff; margin-top: 2px;
        }
        .chip.alta { background: var(--error-color, #db4437); }
        .chip.media { background: var(--warning-color, #ffa600); }
        .chip.bassa { background: var(--disabled-text-color, #9e9e9e); }
        .name { font-size: 15px; font-weight: 600; color: var(--primary-text-color); }
        .entity { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
        .detail { font-size: 13px; color: var(--secondary-text-color); margin-top: 2px; }
        .empty { font-size: 16px; color: var(--secondary-text-color); padding: 24px 0; }
        .empty.ok { color: var(--success-color, #4caf50); }
      </style>
      <div class="header">
        <ha-icon icon="mdi:stethoscope"></ha-icon>
        <h1>Home Doctor</h1>
      </div>
      <div class="summary">
        ${
          sensor
            ? `${problemi.length} problemi · ${conteggi.alta || 0} alta · ${
                conteggi.media || 0
              } media · ${conteggi.bassa || 0} bassa${
                ultimo
                  ? ` · ultimo controllo ${new Date(ultimo).toLocaleString("it-IT")}`
                  : ""
              }`
            : ""
        }
      </div>
      <div class="content">${body}</div>
    `;
    if (html !== this._lastRender) {
      this._lastRender = html;
      this.shadowRoot.innerHTML = html;
    }
  }
}

customElements.define("home-doctor-panel", HomeDoctorPanel);
