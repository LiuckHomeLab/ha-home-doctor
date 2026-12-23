"""Logica pura di rilevamento problemi (testabile senza Home Assistant).

Input: lista di dict con entity_id, state, attributes e opzionalmente
last_changed / created_at (datetime o ISO), device_id, device_name.
Output: lista di problemi (dict) e mappa first_seen aggiornata.
"""

from __future__ import annotations

import datetime
import re
from typing import Any

# Tipi di problema
TIPO_UNAVAILABLE = "unavailable"
TIPO_UNKNOWN = "unknown"
TIPO_GHOST = "ghost"
TIPO_BATTERY = "battery_low"
TIPO_AUTOMATION_UNAVAILABLE = "automation_unavailable"
TIPO_AUTOMATION_NEVER = "automation_never_run"
TIPO_AUTOMATION_STALE = "automation_stale"
TIPO_BROKEN_REFERENCE = "broken_reference"
TIPO_INTEGRATION_ERROR = "integration_error"
TIPO_UPDATE_PENDING = "update_pending"
TIPO_BATTERY_DRAINING = "battery_draining"
TIPO_INTEGRATION_UNUSED = "integration_unused"

GRAVITA_ALTA = "alta"
GRAVITA_MEDIA = "media"
GRAVITA_BASSA = "bassa"
_GRAVITA_ORDER = {GRAVITA_ALTA: 0, GRAVITA_MEDIA: 1, GRAVITA_BASSA: 2}

# Domini in cui un unavailable e' particolarmente rilevante.
_DOMINI_IMPORTANTI = {
    "alarm_control_panel",
    "climate",
    "cover",
    "light",
    "lock",
    "switch",
}


def _parse_dt(value: Any) -> datetime.datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        dt = value
    else:
        try:
            dt = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt


def _nome(state: dict[str, Any]) -> str:
    return (
        state.get("attributes", {}).get("friendly_name")
        or state["entity_id"]
    )


def _problema(
    key: str,
    tipo: str,
    entity_id: str,
    nome: str,
    dettaglio: str,
    gravita: str,
    da_quando: datetime.datetime | None = None,
    dispositivo: str | None = None,
    entita: list[str] | None = None,
    automation_id: str | None = None,
    marketplace_repository: str | None = None,
    device_id: str | None = None,
    config_entry_id: str | None = None,
    integration_domain: str | None = None,
    integration_state: str | None = None,
) -> dict[str, Any]:
    problema = {
        "key": key,
        "tipo": tipo,
        "entity_id": entity_id,
        "nome": nome,
        "dettaglio": dettaglio,
        "gravita": gravita,
        "da_quando": da_quando.isoformat() if da_quando else None,
        "dispositivo": dispositivo,
        "entita": entita if entita is not None else [entity_id],
    }
    if automation_id:
        problema["automation_id"] = str(automation_id)
    if marketplace_repository:
        problema["marketplace_repository"] = marketplace_repository
    # Contesto per la diagnostica guidata (solo se noto davvero):
    # permette al pannello di aprire dispositivo/integrazione giusti
    # e al backend di rivalidare una eventuale ricarica sicura.
    if device_id:
        problema["device_id"] = str(device_id)
    if config_entry_id:
        problema["config_entry_id"] = str(config_entry_id)
    if integration_domain:
        problema["integration_domain"] = str(integration_domain)
    if integration_state:
        problema["integration_state"] = str(integration_state)
    return problema


def detect_problems(
    states: list[dict[str, Any]],
    now: datetime.datetime,
    *,
    unavailable_hours: float = 24,
    battery_threshold: float = 20,
    stale_automation_days: int = 90,
    excluded_entities: set[str] | None = None,
    excluded_domains: set[str] | None = None,
    first_seen: dict[str, str] | None = None,
    domain_hours: dict[str, float] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Rileva i problemi dagli stati correnti.

    first_seen mappa "unavailable:<entity_id>"/"unknown:<entity_id>" alla
    prima osservazione in quello stato (ISO). Viene aggiornata e ripulita
    dalle entita' tornate normali.
    """
    excluded_entities = excluded_entities or set()
    # conversation/tts/stt unknown finche' Assist non viene usato; person
    # senza tracker resta unknown per design:
    # non sono guasti.
    excluded_domains = (excluded_domains or set()) | {"conversation", "tts", "stt", "person"}
    first_seen = dict(first_seen or {})
    problems: list[dict[str, Any]] = []

    def esclusa(entity_id: str) -> bool:
        return (
            entity_id in excluded_entities
            or entity_id.split(".", 1)[0] in excluded_domains
        )

    # --- unavailable / unknown con persistenza first_seen ---
    # Soglia generale, sovrascrivibile per dominio (0/assente = generale).
    domain_hours = domain_hours or {}

    def soglia_per(entity_id: str) -> datetime.timedelta:
        ore = domain_hours.get(entity_id.split(".", 1)[0]) or unavailable_hours
        return datetime.timedelta(hours=float(ore))
    visti_ora: set[str] = set()
    candidati: dict[str, list[dict[str, Any]]] = {
        TIPO_UNAVAILABLE: [],
        TIPO_UNKNOWN: [],
    }
    for state in states:
        entity_id = state["entity_id"]
        if esclusa(entity_id):
            continue
        valore = state.get("state")
        if valore not in ("unavailable", "unknown"):
            continue
        if state.get("attributes", {}).get("restored"):
            continue  # gestita come fantasma
        if entity_id.startswith("automation.") and valore == "unavailable":
            continue  # gestita tra le automazioni
        tipo = TIPO_UNAVAILABLE if valore == "unavailable" else TIPO_UNKNOWN
        chiave = f"{tipo}:{entity_id}"
        visti_ora.add(chiave)
        inizio = _parse_dt(first_seen.get(chiave))
        last_changed = _parse_dt(state.get("last_changed"))
        # La data piu' vecchia conosciuta e' la piu' affidabile.
        candidati_inizio = [d for d in (inizio, last_changed) if d]
        da_quando = min(candidati_inizio) if candidati_inizio else now
        first_seen[chiave] = da_quando.isoformat()
        if now - da_quando >= soglia_per(entity_id):
            candidati[tipo].append({**state, "_da_quando": da_quando})

    # Ripulisci first_seen delle entita' tornate normali.
    first_seen = {
        k: v
        for k, v in first_seen.items()
        if k in visti_ora or not k.startswith(("unavailable:", "unknown:"))
    }

    for tipo, lista in candidati.items():
        # Raggruppa per dispositivo quando piu' entita' dello stesso
        # dispositivo sono fuori uso: un solo problema per dispositivo.
        per_dispositivo: dict[str, list[dict[str, Any]]] = {}
        singoli: list[dict[str, Any]] = []
        for state in lista:
            device_id = state.get("device_id")
            if device_id:
                per_dispositivo.setdefault(device_id, []).append(state)
            else:
                singoli.append(state)
        gruppi: list[list[dict[str, Any]]] = list(singoli and [[s] for s in singoli] or [])
        for gruppo in per_dispositivo.values():
            gruppi.append(gruppo)
        for gruppo in gruppi:
            primo = gruppo[0]
            dominio = primo["entity_id"].split(".", 1)[0]
            if tipo == TIPO_UNAVAILABLE:
                gravita = (
                    GRAVITA_ALTA if dominio in _DOMINI_IMPORTANTI else GRAVITA_MEDIA
                )
                etichetta = "non raggiungibile"
                etichetta_plurale = "non raggiungibili"
            else:
                gravita = GRAVITA_MEDIA
                etichetta = "in stato sconosciuto (unknown)"
                etichetta_plurale = "in stato sconosciuto (unknown)"
            da_quando = min(s["_da_quando"] for s in gruppo)
            ore = int((now - da_quando).total_seconds() // 3600)
            if len(gruppo) > 1:
                device_name = primo.get("device_name") or "Dispositivo"
                nomi = ", ".join(_nome(s) for s in gruppo)
                problems.append(
                    _problema(
                        key=f"{tipo}_device:{primo['device_id']}",
                        tipo=tipo,
                        entity_id=primo["entity_id"],
                        nome=device_name,
                        dettaglio=(
                            f"{len(gruppo)} entità {etichetta_plurale} da circa {ore} ore: {nomi}"
                        ),
                        gravita=gravita,
                        da_quando=da_quando,
                        dispositivo=device_name,
                        entita=[g["entity_id"] for g in gruppo],
                        device_id=primo.get("device_id"),
                    )
                )
            else:
                problems.append(
                    _problema(
                        key=f"{tipo}:{primo['entity_id']}",
                        tipo=tipo,
                        entity_id=primo["entity_id"],
                        nome=_nome(primo),
                        dettaglio=f"Entità {etichetta} da circa {ore} ore",
                        gravita=gravita,
                        da_quando=da_quando,
                        dispositivo=primo.get("device_name"),
                        device_id=primo.get("device_id"),
                    )
                )

    fantasmi: list[dict[str, Any]] = []
    for state in states:
        entity_id = state["entity_id"]
        if esclusa(entity_id):
            continue
        attrs = state.get("attributes", {})
        valore = state.get("state")

        # --- entita' fantasma (raggruppate sotto) ---
        if attrs.get("restored"):
            fantasmi.append(state)
            continue

        # --- batterie scariche ---
        # I telefoni (mobile_app) si ricaricano ogni giorno: non sono
        # un problema da segnalare.
        if attrs.get("device_class") == "battery" and state.get("platform") != "mobile_app":
            if entity_id.startswith("binary_sensor.") and valore == "on":
                problems.append(
                    _problema(
                        key=f"battery:{entity_id}",
                        tipo=TIPO_BATTERY,
                        entity_id=entity_id,
                        nome=_nome(state),
                        dettaglio="Batteria scarica (segnalata dal dispositivo)",
                        gravita=GRAVITA_MEDIA,
                        dispositivo=state.get("device_name"),
                        device_id=state.get("device_id"),
                    )
                )
            else:
                try:
                    livello = float(valore)
                except (TypeError, ValueError):
                    livello = None
                if livello is not None and livello < battery_threshold:
                    problems.append(
                        _problema(
                            key=f"battery:{entity_id}",
                            tipo=TIPO_BATTERY,
                            entity_id=entity_id,
                            nome=_nome(state),
                            dettaglio=f"Batteria al {livello:g}%",
                            gravita=GRAVITA_ALTA if livello < 10 else GRAVITA_MEDIA,
                            dispositivo=state.get("device_name"),
                            device_id=state.get("device_id"),
                        )
                    )

        # --- automazioni ---
        if entity_id.startswith("automation."):
            if valore == "unavailable":
                problems.append(
                    _problema(
                        key=f"automation_unavailable:{entity_id}",
                        tipo=TIPO_AUTOMATION_UNAVAILABLE,
                        entity_id=entity_id,
                        nome=_nome(state),
                        dettaglio="Automazione non disponibile: non può scattare",
                        gravita=GRAVITA_ALTA,
                        automation_id=attrs.get("id"),
                    )
                )
                continue
            if stale_automation_days and stale_automation_days > 0:
                last_triggered = _parse_dt(attrs.get("last_triggered"))
                if last_triggered is None:
                    created = _parse_dt(state.get("created_at"))
                    if created is None or (
                        now - created
                        >= datetime.timedelta(days=stale_automation_days)
                    ):
                        problems.append(
                            _problema(
                                key=f"automation_never:{entity_id}",
                                tipo=TIPO_AUTOMATION_NEVER,
                                entity_id=entity_id,
                                nome=_nome(state),
                                dettaglio="Automazione mai scattata",
                                gravita=GRAVITA_BASSA,
                                automation_id=attrs.get("id"),
                            )
                        )
                elif now - last_triggered >= datetime.timedelta(
                    days=stale_automation_days
                ):
                    giorni = (now - last_triggered).days
                    problems.append(
                        _problema(
                            key=f"automation_stale:{entity_id}",
                            tipo=TIPO_AUTOMATION_STALE,
                            entity_id=entity_id,
                            nome=_nome(state),
                            dettaglio=f"Automazione ferma da {giorni} giorni",
                            gravita=GRAVITA_BASSA,
                            da_quando=last_triggered,
                            automation_id=attrs.get("id"),
                        )
                    )


    # --- fantasmi raggruppati per dispositivo o prefisso del nome ---
    def _prefisso(nome: str) -> str:
        parole = nome.replace("-", " ").split()
        if len(parole) >= 3:
            return " ".join(parole[:2])
        return parole[0] if parole else nome

    gruppi_ghost: dict[str, list[dict[str, Any]]] = {}
    for state in fantasmi:
        if state.get("device_id"):
            chiave = f"device:{state['device_id']}"
        else:
            chiave = f"prefix:{_prefisso(_nome(state)).lower()}"
        gruppi_ghost.setdefault(chiave, []).append(state)
    for chiave, gruppo in gruppi_ghost.items():
        primo = gruppo[0]
        if len(gruppo) == 1:
            problems.append(
                _problema(
                    key=f"ghost:{primo['entity_id']}",
                    tipo=TIPO_GHOST,
                    entity_id=primo["entity_id"],
                    nome=_nome(primo),
                    dettaglio=(
                        "Entità fantasma: la configurazione che la creava "
                        "non esiste più"
                    ),
                    gravita=GRAVITA_BASSA,
                    dispositivo=primo.get("device_name"),
                    device_id=primo.get("device_id"),
                )
            )
        else:
            nome_gruppo = primo.get("device_name") or _prefisso(_nome(primo))
            if chiave.startswith("device:"):
                key = f"ghost_device:{primo['device_id']}"
                dettaglio = (
                    f"{len(gruppo)} entità fantasma di questo dispositivo: "
                    "le configurazioni che le creavano non esistono più"
                )
            else:
                key = f"ghost_prefix:{chiave.split(':', 1)[1]}"
                dettaglio = (
                    f"{len(gruppo)} entità fantasma collegate a "
                    f"«{nome_gruppo}»: le configurazioni che le creavano "
                    "non esistono più"
                )
            problems.append(
                _problema(
                    key=key,
                    tipo=TIPO_GHOST,
                    entity_id=primo["entity_id"],
                    nome=nome_gruppo,
                    dettaglio=dettaglio,
                    gravita=GRAVITA_BASSA,
                    dispositivo=primo.get("device_name"),
                    entita=[g["entity_id"] for g in gruppo],
                    device_id=primo.get("device_id"),
                )
            )

    problems.sort(
        key=lambda p: (_GRAVITA_ORDER[p["gravita"]], p["tipo"], p["nome"].lower())
    )
    return problems, first_seen


def punteggio_salute(problems: list[dict[str, Any]]) -> int:
    """Punteggio 0-100: penalita' per gravita', con tetto per fascia.

    Alta -10 (max -40), media -4 (max -24), bassa -1 (max -16): tanti
    problemi lievi non devono azzerare il punteggio da soli.
    """
    conteggi = {GRAVITA_ALTA: 0, GRAVITA_MEDIA: 0, GRAVITA_BASSA: 0}
    for problema in problems:
        if problema.get("gravita") in conteggi:
            conteggi[problema["gravita"]] += 1
    penalita = (
        min(conteggi[GRAVITA_ALTA] * 10, 40)
        + min(conteggi[GRAVITA_MEDIA] * 4, 24)
        + min(conteggi[GRAVITA_BASSA] * 1, 16)
    )
    return max(0, 100 - penalita)


def sort_problems(problems: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ordina per gravita', tipo e nome."""
    return sorted(
        problems,
        key=lambda p: (_GRAVITA_ORDER[p["gravita"]], p["tipo"], p["nome"].lower()),
    )


# ---------------------------------------------------------------------------
# Riferimenti rotti nelle automazioni
# ---------------------------------------------------------------------------

_ENTITY_RE = re.compile(r"(?<![\w.])([a-z][a-z0-9_]*\.[a-z0-9_]+)")
# Subito dopo il match: un altro segmento (accesso ad attributo) o
# ".*"/"*" (pattern regex, es. selectattr match 'binary_sensor.x_.*')
# significa che non e' un riferimento a un'entita' precisa. Il controllo
# va fatto sul testo dopo il match greedy: un lookahead nella regex
# farebbe solo accorciare il match (binary_sensor.x_ -> binary_sensor.x).
_ENTITY_SUFFIX_RE = re.compile(r"(?:\.[a-z0-9_*]|\*)")
_ENTITY_FULL_RE = re.compile(r"[a-z][a-z0-9_]*\.[a-z0-9_]+")
_PLACEHOLDER_RE = re.compile(
    r"(TUO_|YOUR_|PLACEHOLDER|XXX|TODO|CHANGE_?ME)", re.IGNORECASE
)
# Solo i domini entita' noti di Home Assistant possono formare un
# riferimento verificabile. In particolare, accessi ad attributi di
# variabili template (today.condition, data.action, item.summary) e
# nomi pacchetto (com.fracarro) non sono entity_id.
_DOMINI_ENTITA = {
    "air_quality", "alarm_control_panel", "assist_satellite",
    "automation", "binary_sensor", "button", "calendar", "camera",
    "climate", "conversation", "counter", "cover", "date", "datetime",
    "device", "device_tracker", "event", "fan", "geo_location", "group",
    "humidifier", "image", "input_boolean", "input_button",
    "input_datetime", "input_number", "input_select", "input_text",
    "lawn_mower", "light", "lock", "media_player", "notify", "number",
    "persistent_notification", "person", "remote", "scene", "schedule",
    "script", "select", "sensor", "siren", "stt", "sun", "switch", "tag",
    "text", "time", "timer", "todo", "tts", "update", "vacuum", "valve",
    "wake_word", "water_heater", "weather", "zone",
}
# Radici sempre disponibili nei template delle automazioni: non sono
# domini, anche quando l'accesso successivo ha la forma dominio.oggetto.
_RADICI_TEMPLATE = {"trigger", "this", "repeat", "namespace"}
_HASH_32_RE = re.compile(r"[0-9a-fA-F]{32}")
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_TEMPLATE_VAR_RE = re.compile(
    r"{%-?\s*(?:set|for)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*)"
)


def _variabili_definite(config: Any) -> set[str]:
    """Nomi definiti da variables/response_variable/template locali."""
    definite: set[str] = set()

    def raccogli(node: Any) -> None:
        if isinstance(node, dict):
            variabili = node.get("variables")
            if isinstance(variabili, dict):
                definite.update(
                    nome for nome in variabili if isinstance(nome, str)
                )
            risposta = node.get("response_variable")
            if isinstance(risposta, str) and risposta.strip():
                definite.add(risposta.strip())
            elif isinstance(risposta, dict):
                definite.update(
                    nome for nome in risposta if isinstance(nome, str)
                )
            for valore in node.values():
                raccogli(valore)
        elif isinstance(node, (list, tuple)):
            for item in node:
                raccogli(item)
        elif isinstance(node, str):
            for gruppo in _TEMPLATE_VAR_RE.findall(node):
                definite.update(
                    nome.strip() for nome in gruppo.split(",") if nome.strip()
                )

    raccogli(config)
    return definite


def _riferimento_entita_valido(
    riferimento: str, radici_escluse: set[str]
) -> bool:
    """True se ha forma entity_id e dominio HA noto/non shadowato."""
    if _HASH_32_RE.fullmatch(riferimento) or _UUID_RE.fullmatch(riferimento):
        return False
    if not _ENTITY_FULL_RE.fullmatch(riferimento):
        return False
    dominio = riferimento.split(".", 1)[0]
    return dominio in _DOMINI_ENTITA and dominio not in radici_escluse


def extract_references(config: Any) -> tuple[set[str], set[str]]:
    """Estrae (entity_id citati, destinatari notify) da una config.

    Ricorsivo su dict/list/str: chiavi entity_id (str o lista), servizi
    notify.* e pattern entity_id dentro template/stringhe. I pattern
    sono accettati solo per domini Home Assistant noti e mai quando la
    radice e' una variabile template nota o definita nell'automazione.
    """
    entities: set[str] = set()
    notify_targets: set[str] = set()
    radici_escluse = _RADICI_TEMPLATE | _variabili_definite(config)

    def visita(node: Any, chiave: str | None = None) -> None:
        if isinstance(node, dict):
            servizio = node.get("service") or node.get("action")
            if isinstance(servizio, str) and servizio.startswith("notify."):
                notify_targets.add(servizio)
            for k, v in node.items():
                visita(v, k)
        elif isinstance(node, (list, tuple)):
            for item in node:
                visita(item, chiave)
        elif isinstance(node, str):
            if chiave in (
                "service", "action", "description", "alias",
                "trigger", "platform", "condition",
            ):
                # Nome di servizio, tipo di trigger/condizione (es. il
                # device trigger "event.received", l'entita' vera sta in
                # target.entity_id) o prosa: non e' un riferimento.
                return
            valore = node.strip()
            if chiave == "entity_id" and _riferimento_entita_valido(
                valore, radici_escluse
            ):
                entities.add(valore)
            for trovato in _ENTITY_RE.finditer(node):
                if _ENTITY_SUFFIX_RE.match(node, trovato.end()):
                    continue
                match = trovato.group(1)
                if match.startswith("notify."):
                    # notify.* in una stringa e' un servizio/gruppo
                    # legacy (es. notify.gruppo_famiglia), non un'entita':
                    # come entita' conta solo sotto chiave entity_id.
                    notify_targets.add(match)
                elif _riferimento_entita_valido(match, radici_escluse):
                    entities.add(match)
            if valore.startswith("notify."):
                notify_targets.add(valore)

    visita(config)
    entities.discard("")
    return entities, notify_targets


def detect_broken_references(
    automations: list[dict[str, Any]],
    known_entities: set[str],
    *,
    excluded_entities: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Automazioni che citano entita'/notify inesistenti o placeholder.

    automations: [{entity_id, nome, automation_id, config}]
    known_entities: entity_id esistenti (stati + registry).
    """
    excluded_entities = excluded_entities or set()
    problems: list[dict[str, Any]] = []
    for auto in automations:
        entity_id = auto.get("entity_id") or ""
        if entity_id in excluded_entities:
            continue
        citate, notify = extract_references(auto.get("config") or {})
        rotte = sorted(
            e for e in citate
            if e not in known_entities and e != entity_id
        )
        placeholder = sorted(
            n for n in notify
            if _PLACEHOLDER_RE.search(n) or n not in known_entities
        )
        # notify.* citato come servizio: se esiste come entita' notify ok;
        # i servizi notify legacy senza entita' non sono verificabili,
        # quindi segnala solo placeholder evidenti o mai esistiti in
        # forma entity_id. Per prudenza: placeholder sempre, altri solo
        # se nessun notify esiste affatto con quel nome nel registry.
        placeholder = [n for n in placeholder if _PLACEHOLDER_RE.search(n)]
        if not rotte and not placeholder:
            continue
        parti = []
        if rotte:
            parti.append(
                "cita entità inesistenti: " + ", ".join(rotte[:6])
                + (f" e altre {len(rotte) - 6}" if len(rotte) > 6 else "")
            )
        if placeholder:
            parti.append(
                "destinatario notifica segnaposto: " + ", ".join(placeholder)
            )
        problems.append(
            _problema(
                key=f"broken_reference:{entity_id or auto.get('automation_id')}",
                tipo=TIPO_BROKEN_REFERENCE,
                entity_id=entity_id or "automation.sconosciuta",
                nome=auto.get("nome") or entity_id,
                dettaglio="; ".join(parti)[0].upper() + "; ".join(parti)[1:],
                gravita=GRAVITA_ALTA,
                entita=[entity_id] if entity_id else [],
                automation_id=auto.get("automation_id"),
            )
        )
    return problems


# ---------------------------------------------------------------------------
# Errori integrazioni e aggiornamenti in attesa
# ---------------------------------------------------------------------------

_STATI_ENTRY_ERRORE = {"setup_error", "setup_retry", "migration_error", "failed_unload"}


def detect_integration_errors(
    entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Config entry in errore. entries: [{domain,title,state,disabled}]"""
    problems: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("disabled"):
            continue
        stato = str(entry.get("state") or "")
        # ConfigEntryState puo' arrivare come enum: normalizza il nome.
        stato = stato.split(".")[-1].lower()
        if stato not in _STATI_ENTRY_ERRORE:
            continue
        gravita = GRAVITA_MEDIA if stato == "setup_retry" else GRAVITA_ALTA
        dettaglio = {
            "setup_error": "Integrazione in errore di configurazione: non si carica",
            "setup_retry": "Integrazione che riprova a caricarsi da tempo senza riuscirci",
            "migration_error": "Errore di migrazione della configurazione",
            "failed_unload": "Integrazione che non si scarica correttamente",
        }[stato]
        problems.append(
            _problema(
                key=f"integration_error:{entry.get('domain')}:{entry.get('entry_id', '')}",
                tipo=TIPO_INTEGRATION_ERROR,
                entity_id=f"config_entry.{entry.get('domain')}",
                nome=entry.get("title") or entry.get("domain") or "Integrazione",
                dettaglio=dettaglio,
                gravita=gravita,
                entita=[],
                config_entry_id=entry.get("entry_id"),
                integration_domain=entry.get("domain"),
                integration_state=stato,
            )
        )
    return problems


def detect_pending_updates(
    states: list[dict[str, Any]],
    now: datetime.datetime,
    *,
    update_days: float = 14,
    first_seen: dict[str, str] | None = None,
    excluded_entities: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Entita' update.* con aggiornamento disponibile da oltre N giorni."""
    first_seen = dict(first_seen or {})
    excluded_entities = excluded_entities or set()
    problems: list[dict[str, Any]] = []
    visti: set[str] = set()
    if not update_days or update_days <= 0:
        return problems, {
            k: v for k, v in first_seen.items() if not k.startswith("update:")
        }
    for state in states:
        entity_id = state["entity_id"]
        if not entity_id.startswith("update.") or entity_id in excluded_entities:
            continue
        if state.get("state") != "on":
            continue
        if state.get("attributes", {}).get("restored"):
            continue
        chiave = f"update:{entity_id}"
        visti.add(chiave)
        inizio = _parse_dt(first_seen.get(chiave))
        last_changed = _parse_dt(state.get("last_changed"))
        candidati = [d for d in (inizio, last_changed) if d]
        da_quando = min(candidati) if candidati else now
        first_seen[chiave] = da_quando.isoformat()
        giorni = (now - da_quando).days
        if now - da_quando >= datetime.timedelta(days=update_days):
            attrs = state.get("attributes", {})
            versione = attrs.get("latest_version")
            problems.append(
                _problema(
                    key=chiave,
                    tipo=TIPO_UPDATE_PENDING,
                    entity_id=entity_id,
                    nome=_nome(state),
                    dettaglio=(
                        f"Aggiornamento disponibile da {giorni} giorni"
                        + (f" (versione {versione})" if versione else "")
                    ),
                    gravita=GRAVITA_BASSA,
                    da_quando=da_quando,
                    dispositivo=state.get("device_name"),
                    device_id=state.get("device_id"),
                )
            )
    first_seen = {
        k: v
        for k, v in first_seen.items()
        if not k.startswith("update:") or k in visti
    }
    return problems, first_seen


# Domini core/di sistema senza entita' per design (o con entita' di
# servizio): mai segnalati come inutilizzati.
DOMINI_SISTEMA_ESCLUSI = {
    "home_doctor", "marketplace", "hassio", "backup", "analytics",
    "go2rtc", "frontend", "http", "websocket_api", "lovelace",
    "recorder", "history", "logbook", "system_health", "diagnostics",
    "repairs", "energy", "person", "zone", "sun", "tag", "conversation",
    "browser_mod", "google_assistant_sdk_custom",
}


def detect_unused_integrations(
    entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Config entry morte o inutilizzate.

    entries: [{domain, title, entry_id, state, disabled|disabled_by,
               entities_total, entities_enabled, entities_disabled}]
    Non duplica integration_error: gli stati di errore sono saltati.
    """
    problems: list[dict[str, Any]] = []
    for entry in entries:
        domain = entry.get("domain") or ""
        if domain in DOMINI_SISTEMA_ESCLUSI:
            continue
        if entry.get("source") == "ignore":
            continue  # scoperta ignorata dall'utente: non e' un problema
        stato = str(entry.get("state") or "").split(".")[-1].lower()
        if stato in _STATI_ENTRY_ERRORE:
            continue  # gia' coperto da integration_error
        disabilitata = bool(entry.get("disabled") or entry.get("disabled_by"))
        totale = int(entry.get("entities_total") or 0)
        abilitate = int(entry.get("entities_enabled") or 0)
        if disabilitata:
            if totale == 0:
                continue
            dettaglio = (
                f"Integrazione disabilitata con {totale} entità residue: "
                "rimuovila se non la usi più"
            )
        elif stato == "not_loaded" and abilitate == 0:
            dettaglio = "Configurata ma non caricata e senza entità attive"
        elif stato == "loaded" and totale > 0 and abilitate == 0:
            dettaglio = "Caricata ma nessuna entità attiva"
        else:
            continue
        problems.append(
            _problema(
                key=f"integration_unused:{domain}:{entry.get('entry_id', '')}",
                tipo=TIPO_INTEGRATION_UNUSED,
                entity_id=f"config_entry.{domain}",
                nome=entry.get("title") or domain or "Integrazione",
                dettaglio=dettaglio,
                gravita=GRAVITA_BASSA,
                entita=[],
                config_entry_id=entry.get("entry_id"),
                integration_domain=domain,
                integration_state=stato,
            )
        )
    return problems


# ---------------------------------------------------------------------------
# Batterie in calo rapido
# ---------------------------------------------------------------------------


def update_battery_history(
    history: dict[str, list[list[Any]]],
    states: list[dict[str, Any]],
    now: datetime.datetime,
    *,
    keep_days: int = 30,
) -> dict[str, list[list[Any]]]:
    """Campiona i livelli batteria: max 1 campione/giorno per entita'.

    history: {entity_id: [[data_iso, livello], ...]}
    """
    oggi = now.date().isoformat()
    limite = (now - datetime.timedelta(days=keep_days)).date().isoformat()
    nuova: dict[str, list[list[Any]]] = {}
    for entity_id, campioni in (history or {}).items():
        tenuti = [c for c in campioni if str(c[0]) >= limite]
        if tenuti:
            nuova[entity_id] = tenuti
    for state in states:
        attrs = state.get("attributes", {})
        if attrs.get("device_class") != "battery":
            continue
        if state.get("platform") == "mobile_app":
            continue
        if state["entity_id"].startswith("binary_sensor."):
            continue
        try:
            livello = float(state.get("state"))
        except (TypeError, ValueError):
            continue
        campioni = nuova.setdefault(state["entity_id"], [])
        if campioni and campioni[-1][0] == oggi:
            campioni[-1][1] = livello
        else:
            campioni.append([oggi, livello])
    return nuova


def detect_battery_drain(
    states: list[dict[str, Any]],
    history: dict[str, list[list[Any]]],
    now: datetime.datetime,
    *,
    battery_threshold: float = 20,
    min_days: int = 7,
    horizon_days: int = 30,
    excluded_entities: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Batterie sopra soglia ma in calo tale da esaurirsi entro l'orizzonte."""
    excluded_entities = excluded_entities or set()
    nomi = {s["entity_id"]: s for s in states}
    problems: list[dict[str, Any]] = []
    for entity_id, campioni in (history or {}).items():
        if entity_id in excluded_entities or len(campioni) < 2:
            continue
        ordinati = sorted(campioni, key=lambda c: str(c[0]))
        prima_data = _parse_dt(ordinati[0][0] + "T00:00:00+00:00")
        ultima_data = _parse_dt(ordinati[-1][0] + "T00:00:00+00:00")
        if not prima_data or not ultima_data:
            continue
        span_giorni = (ultima_data - prima_data).days
        if span_giorni < min_days:
            continue
        livello_inizio = float(ordinati[0][1])
        livello_ora = float(ordinati[-1][1])
        # Sotto soglia e' gia' segnalata come battery_low; ricarica
        # recente (salita) azzera il senso del calo.
        if livello_ora < battery_threshold or livello_ora >= livello_inizio:
            continue
        calo_giorno = (livello_inizio - livello_ora) / span_giorni
        if calo_giorno <= 0:
            continue
        giorni_restanti = livello_ora / calo_giorno
        if giorni_restanti > horizon_days:
            continue
        state = nomi.get(entity_id, {"entity_id": entity_id, "attributes": {}})
        problems.append(
            _problema(
                key=f"battery_draining:{entity_id}",
                tipo=TIPO_BATTERY_DRAINING,
                entity_id=entity_id,
                nome=_nome(state),
                dettaglio=(
                    f"Batteria al {livello_ora:g}% in calo di circa "
                    f"{calo_giorno * 7:.0f}% a settimana: esaurimento "
                    f"stimato tra {max(1, round(giorni_restanti))} giorni"
                ),
                gravita=GRAVITA_MEDIA,
                dispositivo=state.get("device_name"),
                device_id=state.get("device_id"),
            )
        )
    return problems


# ---------------------------------------------------------------------------
# Problemi ignorati / posticipati
# ---------------------------------------------------------------------------


def filter_ignored(
    problems: list[dict[str, Any]],
    ignored: dict[str, str | None],
    now: datetime.datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str | None]]:
    """Separa attivi/ignorati; scade le posticipazioni finite.

    ignored: {key: iso_scadenza | None (sempre)}
    """
    ignored = dict(ignored or {})
    attivi: list[dict[str, Any]] = []
    ignorati: list[dict[str, Any]] = []
    for problema in problems:
        chiave = problema["key"]
        if chiave not in ignored:
            attivi.append(problema)
            continue
        scadenza = _parse_dt(ignored[chiave]) if ignored[chiave] else None
        if scadenza is not None and scadenza <= now:
            del ignored[chiave]
            attivi.append(problema)
        else:
            ignorati.append(
                {**problema, "ignorato_fino": ignored[chiave]}
            )
    # Dimentica ignorati di problemi non piu' presenti solo se scaduti:
    # quelli "sempre" restano, cosi' se il problema ricompare resta muto.
    return attivi, ignorati, ignored


def aggiorna_storico_punteggio(
    storico: list[dict[str, Any]],
    punteggio: int,
    now: datetime.datetime,
    *,
    keep_days: int = 90,
) -> list[dict[str, Any]]:
    """Un punto al giorno (l'ultimo del giorno vince), max keep_days."""
    oggi = now.date().isoformat()
    limite = (now - datetime.timedelta(days=keep_days)).date().isoformat()
    punti = [
        p for p in (storico or [])
        if str(p.get("data", "")) >= limite and p.get("data") != oggi
    ]
    punti.append({"data": oggi, "punteggio": int(punteggio)})
    punti.sort(key=lambda p: p["data"])
    return punti


# ---------------------------------------------------------------------------
# Installato ma non usato (Marketplace / add-on / card frontend)
# ---------------------------------------------------------------------------
#
# Controllo prudente, gravita' bassa: i dati disponibili (update entity
# Marketplace/add-on, config entry attive, testo delle dashboard lette)
# non provano con certezza che qualcosa sia inutile. Si segnalano solo
# casi con mappa nota o duplicati evidenti; il suggerimento nel pannello
# invita a verificare prima di rimuovere.

TIPO_MARKETPLACE_UNUSED = "marketplace_unused"

# Titoli di sistema: mai segnalati.
_TITOLI_SISTEMA = {
    "homeassistantcore", "homeassistantsupervisor",
    "homeassistantoperatingsystem", "homedoctor",
}

# Gruppi di nomi normalizzati che sono la stessa cosa installata due
# volte (alias noti). Chiave gruppo -> nomi normalizzati.
_GRUPPI_DUPLICATI_NOTI = {
    "bill_tracker": {"billtracker", "billy"},
    "midea_lan": {"mideaairapplianceslan", "mideaaclan"},
}

# Nome pacchetto normalizzato -> dominio config entry atteso.
# Solo integrazioni "vere": strumenti frontend/servizio che possono
# lavorare senza config entry (card-mod, decluttering, ecc.) esclusi.
_NOME_DOMINIO_NOTO = {
    "alexamediaplayer": "alexa_media",
    "automationapi": "automation_api",
    "billtracker": "bill_tracker",
    "billy": "bill_tracker",
    "blinkliveviewproxy": "blink_liveview_proxy",
    "blueprintstudio": "blueprint_studio",
    "browsermod": "browser_mod",
    "cardwalletintegration": "cardwallet",
    "googleassistantsdkcustom": "google_assistant_sdk_custom",
    "googlehome": "google_home",
    "homeconnectdirect": "homeconnect_ws",
    "homedoctor": "home_doctor",
    "localthings": "localthings",
    "localtuya": "localtuya",
    "merosslan": "meross_lan",
    "mideaaclan": "midea_ac_lan",
    "mideaairapplianceslan": "midea_ac_lan",
    "networkscanner": "network_scanner",
    "octopusenergyitaly": "octopus_energy_it",
    "octopusitalytariffe": "octopus_tariffe",
    "petkit": "petkit",
    "seritrifiuti": "serit_rifiuti",
    "uilovelaceminimalist": "ui_lovelace_minimalist",
}

# Card frontend note: nome pacchetto normalizzato -> prefissi tag
# cercati come "custom:<tag>" nelle dashboard lette. card-mod esclusa
# di proposito: agisce via CSS, non compare come tag nelle dashboard.
_CARD_NOTE = {
    "apexchartscard": ("apexcharts-card",),
    "autoentities": ("auto-entities",),
    "buttoncard": ("button-card",),
    "declutteringcard": ("decluttering-card",),
    "entityprogresscard": ("entity-progress-card",),
    "layoutcard": ("layout-card",),
    "lightentitycard": ("light-entity-card",),
    "minigraphcard": ("mini-graph-card",),
    "minimediaplayer": ("mini-media-player",),
    "mushroom": ("mushroom-",),
    "rgblightcard": ("rgb-light-card",),
    "simpleweathercard": ("simple-weather-card",),
    "stackincard": ("stack-in-card",),
    "swipecard": ("swipe-card",),
    "tabbedcard": ("tabbed-card",),
    "verticalstackincard": ("vertical-stack-in-card",),
    "washingmachineanimatedcard": ("washing-machine-animated-card",),
}

# Add-on con dipendenza certa da un dominio attivo.
_ADDON_DOMINIO_RICHIESTO = {
    "mosquittobroker": ("mqtt", "l'integrazione MQTT non è attiva"),
    "homeassistantmatterhub": ("matter", "l'integrazione Matter non è attiva"),
}
# Add-on strumento di prova/diagnostica: segnalati come da verificare.
_ADDON_STRUMENTO = {"amira", "habenchmark"}


def _normalizza_nome(nome: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(nome or "").lower())


_RELEASE_URL_REPO = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:/releases(?:/|$)|\.git$|$)"
)


def marketplace_repository_from_release_url(url: Any) -> str | None:
    """owner/repo dal release_url di una update entity Marketplace."""
    match = _RELEASE_URL_REPO.match(str(url or "").strip())
    return match.group(1) if match else None


def detect_marketplace_unused(
    update_entities: list[dict[str, Any]],
    active_domains: set[str] | None = None,
    dashboard_texts: list[str] | None = None,
    *,
    recorder_uses_mariadb: bool | None = None,
) -> list[dict[str, Any]]:
    """Pacchetti Marketplace/add-on/card installati ma (forse) non usati.

    update_entities: [{entity_id, title|name, installed_version,
    platform}] — solo platform marketplace/hassio (o assente nei test);
    le update entity firmware dei dispositivi sono ignorate.
    active_domains: domini con config entry caricata e non disabilitata.
    dashboard_texts: config dashboard serializzate che e' stato
    possibile leggere; se vuota/None le card non vengono segnalate
    (nessuna evidenza). Le dashboard YAML non lette restano un limite:
    il dettaglio dice "non trovata nelle dashboard lette".
    recorder_uses_mariadb: True/False se noto, None se ignoto.
    """
    active_domains = active_domains or set()
    problems: list[dict[str, Any]] = []
    segnalati: set[str] = set()  # nomi normalizzati gia' segnalati

    voci: list[dict[str, Any]] = []
    for voce in update_entities or []:
        platform = voce.get("platform")
        if platform and platform not in ("marketplace", "hassio"):
            continue  # firmware dispositivo ecc.
        titolo = voce.get("title") or voce.get("name") or voce.get("entity_id")
        norm = _normalizza_nome(titolo)
        if not norm or norm in _TITOLI_SISTEMA:
            continue
        voci.append({**voce, "_titolo": str(titolo), "_norm": norm})

    def aggiungi(chiave: str, voce: dict[str, Any], dettaglio: str,
                 entita: list[str] | None = None) -> None:
        problems.append(
            _problema(
                key=f"marketplace_unused:{chiave}",
                tipo=TIPO_MARKETPLACE_UNUSED,
                entity_id=voce.get("entity_id") or "update.marketplace",
                nome=voce["_titolo"],
                dettaglio=dettaglio,
                gravita=GRAVITA_BASSA,
                entita=entita or [voce["entity_id"]],
                # Solo pacchetti Marketplace (non add-on hassio) e solo
                # se la voce e' una sola: per i duplicati non e' chiaro
                # quale delle due rimuovere, niente pulsante diretto.
                marketplace_repository=(
                    marketplace_repository_from_release_url(
                        voce.get("release_url")
                    )
                    if voce.get("platform") in (None, "marketplace")
                    and len(entita or [voce["entity_id"]]) == 1
                    else None
                ),
            )
        )

    # 1) Duplicati evidenti: stesso titolo, o alias noti installati
    #    entrambi (anche con versioni uguali, caso Bill Tracker/Billy).
    per_titolo: dict[str, list[dict[str, Any]]] = {}
    for voce in voci:
        per_titolo.setdefault(voce["_norm"], []).append(voce)
    for norm, gruppo in per_titolo.items():
        if len(gruppo) > 1:
            aggiungi(
                f"duplicato:{norm}",
                gruppo[0],
                "Installato due volte: compaiono "
                f"{len(gruppo)} voci di aggiornamento con lo stesso nome. "
                "Verifica prima di rimuovere una delle due",
                entita=[v["entity_id"] for v in gruppo],
            )
            segnalati.add(norm)
    for gruppo_id, nomi in _GRUPPI_DUPLICATI_NOTI.items():
        presenti = [v for v in voci if v["_norm"] in nomi]
        nomi_presenti = {v["_norm"] for v in presenti}
        if len(nomi_presenti) > 1:
            titoli = " e ".join(sorted({v["_titolo"] for v in presenti}))
            versioni = {
                str(v.get("installed_version"))
                for v in presenti if v.get("installed_version")
            }
            extra = (
                f" (stessa versione {next(iter(versioni))})"
                if len(versioni) == 1 else ""
            )
            aggiungi(
                f"duplicato:{gruppo_id}",
                presenti[0],
                f"Possibile duplicato: {titoli} sembrano la stessa cosa "
                f"installata due volte{extra}. Verifica prima di "
                "rimuovere una delle due",
                entita=[v["entity_id"] for v in presenti],
            )
            segnalati |= nomi_presenti

    testo_dashboard = "\n".join(dashboard_texts or []).lower()
    dashboard_lette = bool(dashboard_texts)

    for voce in voci:
        norm = voce["_norm"]
        if norm in segnalati:
            continue

        # 2) Card frontend mai citate nelle dashboard lette.
        if norm in _CARD_NOTE:
            if not dashboard_lette:
                continue  # nessuna evidenza: silenzio
            if any(
                f"custom:{tag}" in testo_dashboard
                for tag in _CARD_NOTE[norm]
            ):
                continue
            aggiungi(
                f"card:{norm}",
                voce,
                "Card installata ma non trovata nelle dashboard lette: "
                "potrebbe stare in una dashboard YAML non letta. "
                "Verifica prima di rimuovere",
            )
            segnalati.add(norm)
            continue

        # 3) Add-on con dipendenza certa non soddisfatta / strumenti.
        if norm in _ADDON_DOMINIO_RICHIESTO:
            dominio, motivo = _ADDON_DOMINIO_RICHIESTO[norm]
            if dominio not in active_domains:
                aggiungi(
                    f"addon:{norm}",
                    voce,
                    f"Add-on installato ma {motivo}: potrebbe non servire. "
                    "Verifica prima di rimuovere",
                )
                segnalati.add(norm)
            continue
        if norm == "mariadb":
            if recorder_uses_mariadb is False:
                aggiungi(
                    "addon:mariadb",
                    voce,
                    "Add-on installato ma il recorder non usa MariaDB: "
                    "potrebbe girare a vuoto. Verifica prima di rimuovere",
                )
                segnalati.add(norm)
            continue
        if norm in _ADDON_STRUMENTO:
            aggiungi(
                f"addon:{norm}",
                voce,
                "Add-on strumento di prova/diagnostica installato: "
                "verifica se serve ancora prima di rimuovere",
            )
            segnalati.add(norm)
            continue

        # 4) Integrazione Marketplace senza config entry attiva
        #    (solo mappa nome->dominio nota; se incerto, silenzio).
        dominio = _NOME_DOMINIO_NOTO.get(norm)
        if dominio and dominio not in active_domains:
            aggiungi(
                f"integrazione:{norm}",
                voce,
                "Installata dal Marketplace ma nessuna configurazione "
                "attiva trovata: verifica prima di rimuovere",
            )
            segnalati.add(norm)

    return problems


# ---------------------------------------------------------------------------
# Risorse di sistema (CPU, RAM, disco, temperatura)
# ---------------------------------------------------------------------------
# Sensori dell'integrazione integrata System Monitor (o equivalenti).
# Se l'utente non configura le entita', vengono auto-rilevate dagli
# entity_id standard e dalle varianti con prefisso dispositivo
# (es. sensor.home_assistant_processor_use) o localizzate. Nessun
# sensore trovato = nessun problema: il controllo resta silenzioso.
#
# CPU e RAM segnalano solo se sopra soglia in modo sostenuto
# (campioni raccolti dal coordinator a ogni cambio di stato): un
# picco breve non e' un problema. Disco e temperatura sono
# istantanei, con isteresi per non far lampeggiare il problema
# intorno alla soglia.

TIPO_SYSTEM_RESOURCE = "system_resource"

# Risorsa -> (nome leggibile, unita', pattern entity_id auto-rilevamento)
_SYSTEM_PATTERNS: dict[str, tuple[str, str, re.Pattern[str]]] = {
    "cpu": (
        "CPU",
        "%",
        re.compile(
            r"(processor_use|processor_usage|cpu_use|cpu_usage|"
            r"uso_processore|utilizzo_cpu|uso_cpu)$"
        ),
    ),
    "ram": (
        "RAM",
        "%",
        re.compile(
            r"(memory_use_percent|memory_usage_percent|memory_use|"
            r"ram_use_percent|uso_memoria_percentuale|"
            r"utilizzo_memoria|uso_ram)$"
        ),
    ),
    "disk": (
        "Disco",
        "%",
        re.compile(
            r"(disk_use_percent|disk_usage_percent|"
            r"uso_disco_percentuale|utilizzo_disco)$"
        ),
    ),
    "temperature": (
        "Temperatura CPU",
        "°C",
        re.compile(
            r"(processor_temperature|cpu_temperature|"
            r"temperatura_processore|temperatura_cpu)$"
        ),
    ),
}

# Entity_id esatti preferiti nell'auto-rilevamento.
_SYSTEM_EXACT = {
    "cpu": "sensor.processor_use",
    "ram": "sensor.memory_use_percent",
    "disk": "sensor.disk_use_percent",
    "temperature": "sensor.processor_temperature",
}

SYSTEM_RESOURCES = tuple(_SYSTEM_PATTERNS)


def _valore_numerico(state: dict[str, Any] | None) -> float | None:
    if not state:
        return None
    try:
        valore = float(str(state.get("state")).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return valore


# Parole chiave per riconoscere una risorsa dal nome quando l'entity_id
# non segue lo schema classico (es. le nuove entita' System Monitor
# "Disk usage (%)" possono chiamarsi sensor.xxx_disk_usage, senza
# suffisso _percent). In quel caso decide l'unita' di misura: senza
# "%" (o "°C") un sensore "disk_use"/"memory_use" e' in GiB e non va
# mai letto come percentuale.
_SYSTEM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "cpu": ("processor", "cpu", "processore"),
    "ram": ("memory", "memoria", "ram"),
    "disk": ("disk", "disco"),
    "temperature": ("temperature", "temperatura"),
}

# Mount point secondari: a parita' di resto vince il disco principale.
_SYSTEM_SECONDARY = ("boot", "efi", "media", "backup", "swap")


def _unita_misura(state: dict[str, Any]) -> str:
    attrs = state.get("attributes") or {}
    return str(attrs.get("unit_of_measurement") or "").strip()


def _candidato_sistema(
    state: dict[str, Any], risorsa: str, unita: str, pattern: re.Pattern[str]
) -> bool:
    if not state["entity_id"].startswith("sensor."):
        return False
    valore = _valore_numerico(state)
    if valore is None:
        return False
    nome = state["entity_id"].split(".", 1)[1]
    attrs = state.get("attributes") or {}
    if attrs.get("device_class") == "battery":
        return False
    if risorsa == "ram" and "swap" in nome:
        return False
    unita_sensore = _unita_misura(state)
    # Unita' dichiarata ma diversa da quella attesa (GiB, MB, °F...):
    # non e' il sensore percentuale/temperatura che cerchiamo.
    if unita_sensore and unita_sensore != unita:
        return False
    if pattern.search(nome):
        return True
    # Nome nuovo senza suffisso classico: serve l'unita' giusta e una
    # parola chiave della risorsa; per le percentuali anche un valore
    # plausibile.
    if unita_sensore != unita:
        return False
    if unita == "%" and not 0 <= valore <= 100:
        return False
    return any(parola in nome for parola in _SYSTEM_KEYWORDS[risorsa])


def resolve_system_sensors(
    states: list[dict[str, Any]],
    configured: dict[str, str | None] | None = None,
) -> dict[str, str]:
    """Risorsa -> entity_id: configurato dall'utente o auto-rilevato.

    Un'entita' configurata ma assente dagli stati viene comunque
    restituita (il controllo la salta finche' non compare). In
    auto-rilevamento vince l'entity_id esatto standard, poi i sensori
    della piattaforma systemmonitor, poi le varianti con prefisso.
    I sensori in GiB (disk_use, memory_use) non vengono mai scambiati
    per percentuali: se dichiarano un'unita' diversa da "%"/"°C"
    sono esclusi, e i nomi nuovi senza suffisso _percent (es.
    "Disk usage (%)") sono riconosciuti da unita' + parola chiave.
    """
    configured = configured or {}
    per_id = {s["entity_id"]: s for s in states}
    risolti: dict[str, str] = {}
    for risorsa, (_nome, unita, pattern) in _SYSTEM_PATTERNS.items():
        scelta = configured.get(risorsa)
        if scelta:
            risolti[risorsa] = scelta
            continue
        esatto = _SYSTEM_EXACT[risorsa]
        if esatto in per_id and _candidato_sistema(
            per_id[esatto], risorsa, unita, pattern
        ):
            risolti[risorsa] = esatto
            continue
        candidati = [
            s
            for s in states
            if _candidato_sistema(s, risorsa, unita, pattern)
        ]
        if not candidati:
            continue
        candidati.sort(
            key=lambda s: (
                s.get("platform") != "systemmonitor",
                any(
                    parola in s["entity_id"]
                    for parola in _SYSTEM_SECONDARY
                ),
                len(s["entity_id"]),
                s["entity_id"],
            )
        )
        risolti[risorsa] = candidati[0]["entity_id"]
    return risolti


# Sensori dettaglio scheda Sistema: stessi System Monitor, nomi EN/IT.
_SYSTEM_DETAIL_PATTERNS: dict[str, tuple[re.Pattern[str], tuple[str, ...]]] = {
    "swap": (re.compile(r"(swap_use_percent|swap_usage_percent|utilizzo_swap|uso_swap)$"), ("%",)),
    "memory_used": (re.compile(r"(memory_use|memory_usage|utilizzo_della_memoria|utilizzo_memoria|uso_memoria)$"), ("MiB", "MB", "GiB", "GB")),
    "memory_free": (re.compile(r"(memory_free|free_memory|memoria_libera)$"), ("MiB", "MB", "GiB", "GB")),
    "disk_used": (re.compile(r"(disk_use|disk_usage|utilizzo_del_disco|utilizzo_disco|uso_disco)$"), ("GiB", "GB", "MiB", "MB")),
    "disk_free": (re.compile(r"(disk_free|free_disk|spazio_libero_su_disco|disco_libero)$"), ("GiB", "GB", "MiB", "MB")),
    "load_1": (re.compile(r"(load_1_min|load_1m|carico_1_min)$"), ("",)),
    "load_5": (re.compile(r"(load_5_min|load_5m|carico_5_min)$"), ("",)),
    "load_15": (re.compile(r"(load_15_min|load_15m|carico_15_min)$"), ("",)),
    "last_boot": (re.compile(r"(last_boot|tempo_di_attivita|ultimo_avvio|uptime)$"), ("",)),
}


def resolve_system_detail_sensors(
    states: list[dict[str, Any]],
) -> dict[str, str]:
    """Dettaglio Sistema -> entity_id auto-rilevato (EN/IT).

    Percentuali e valori assoluti restano distinti tramite unità:
    memory/disk senza ``%``; swap solo percentuale. Ultimo avvio può
    essere timestamp (device_class timestamp) o durata uptime.
    """
    risolti: dict[str, str] = {}
    for chiave, (pattern, unita_ok) in _SYSTEM_DETAIL_PATTERNS.items():
        candidati = []
        for state in states:
            entity_id = state.get("entity_id", "")
            if not entity_id.startswith("sensor."):
                continue
            nome = entity_id.split(".", 1)[1]
            if not pattern.search(nome):
                continue
            attrs = state.get("attributes") or {}
            if attrs.get("device_class") == "battery":
                continue
            unita = _unita_misura(state)
            if chiave == "last_boot":
                if not (
                    attrs.get("device_class") == "timestamp"
                    or _parse_dt(state.get("state"))
                    or _valore_numerico(state) is not None
                ):
                    continue
            else:
                if _valore_numerico(state) is None:
                    continue
                if unita and unita not in unita_ok:
                    continue
                if chiave in {"memory_used", "disk_used"} and unita == "%":
                    continue
            candidati.append(state)
        if candidati:
            candidati.sort(key=lambda st: (
                st.get("platform") != "systemmonitor",
                any(x in st["entity_id"] for x in _SYSTEM_SECONDARY if chiave != "swap"),
                len(st["entity_id"]), st["entity_id"],
            ))
            risolti[chiave] = candidati[0]["entity_id"]
    return risolti


def update_resource_history(
    history: dict[str, Any] | None,
    states: list[dict[str, Any]],
    now: datetime.datetime,
    sensors: dict[str, str],
) -> dict[str, Any]:
    """Campiona i valori correnti delle risorse nello storico.

    Struttura: {"samples": {risorsa: [[iso, valore], ...]},
    "active": {risorsa: bool}}. Campioni al massimo uno ogni 30 s
    per risorsa (salvo attraversamento soglia gestito dal chiamante
    con valori diversi), potati a 2 ore e 240 campioni.
    """
    history = {
        "samples": dict((history or {}).get("samples", {})),
        "active": dict((history or {}).get("active", {})),
    }
    per_id = {s["entity_id"]: s for s in states}
    limite = now - datetime.timedelta(hours=2)
    for risorsa, entity_id in sensors.items():
        valore = _valore_numerico(per_id.get(entity_id))
        campioni = [
            c
            for c in history["samples"].get(risorsa, [])
            if (_parse_dt(c[0]) or limite) >= limite
        ]
        if valore is not None:
            ultimo = _parse_dt(campioni[-1][0]) if campioni else None
            if ultimo is None or (now - ultimo).total_seconds() >= 30:
                campioni.append([now.isoformat(), valore])
        history["samples"][risorsa] = campioni[-240:]
    return history


def _sostenuto(
    campioni: list[list[Any]],
    now: datetime.datetime,
    soglia: float,
    minuti: float,
) -> datetime.datetime | None:
    """Inizio del periodo sopra soglia se dura da almeno `minuti`.

    Richiede campioni che coprano l'intera finestra: il primo
    campione utile deve essere vecchio almeno `minuti` (tolleranza
    30 s per la cadenza di campionamento) e tutti i campioni nella
    finestra devono essere sopra soglia.
    """
    if minuti <= 0:
        return now
    inizio_finestra = now - datetime.timedelta(minutes=minuti)
    parsed = [
        (dt, float(v))
        for iso, v in campioni
        if (dt := _parse_dt(iso)) is not None
    ]
    if not parsed:
        return None
    # Campione a cavallo dell'inizio finestra: l'ultimo prima o al
    # limite, se non troppo vecchio, vale come copertura.
    copertura = [p for p in parsed if p[0] <= inizio_finestra]
    dentro = [p for p in parsed if p[0] > inizio_finestra]
    if not dentro:
        return None
    if copertura:
        if (inizio_finestra - copertura[-1][0]).total_seconds() > 600:
            return None
        rilevanti = [copertura[-1], *dentro]
    else:
        if (dentro[0][0] - inizio_finestra).total_seconds() > 30:
            return None
        rilevanti = dentro
    if any(v < soglia for _dt, v in rilevanti):
        return None
    # Da quando e' sopra soglia senza interruzioni (anche prima
    # della finestra richiesta).
    inizio = rilevanti[0][0]
    for dt, v in reversed(parsed):
        if dt >= inizio:
            continue
        if v < soglia:
            break
        inizio = dt
    return inizio


def detect_system_resources(
    states: list[dict[str, Any]],
    now: datetime.datetime,
    *,
    sensors: dict[str, str],
    history: dict[str, Any] | None = None,
    cpu_threshold: float = 90,
    ram_threshold: float = 90,
    disk_threshold: float = 85,
    disk_critical: float = 95,
    temperature_threshold: float = 80,
    sustain_minutes: float = 10,
    excluded_entities: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Problemi risorse di sistema + storico aggiornato (isteresi).

    CPU/RAM: sopra soglia in modo sostenuto per `sustain_minutes`.
    Disco: media da `disk_threshold`, alta da `disk_critical`.
    Temperatura: media da soglia, alta da soglia+10. Isteresi 5
    punti: un problema attivo si chiude solo scendendo sotto
    soglia-5, cosi' non lampeggia intorno al limite.
    """
    excluded_entities = excluded_entities or set()
    history = update_resource_history(history, states, now, sensors)
    active: dict[str, bool] = history["active"]
    per_id = {s["entity_id"]: s for s in states}
    problems: list[dict[str, Any]] = []

    soglie = {
        "cpu": cpu_threshold,
        "ram": ram_threshold,
        "disk": disk_threshold,
        "temperature": temperature_threshold,
    }
    for risorsa, entity_id in sensors.items():
        if entity_id in excluded_entities:
            active.pop(risorsa, None)
            continue
        state = per_id.get(entity_id)
        valore = _valore_numerico(state)
        if valore is None:
            continue
        nome_risorsa, unita, _pattern = _SYSTEM_PATTERNS[risorsa]
        soglia = float(soglie[risorsa])
        era_attivo = bool(active.get(risorsa))
        da_quando: datetime.datetime | None = None
        dettaglio = ""

        if risorsa in ("cpu", "ram"):
            if valore >= soglia:
                da_quando = _sostenuto(
                    history["samples"].get(risorsa, []),
                    now,
                    soglia,
                    sustain_minutes,
                )
                if da_quando is not None:
                    dettaglio = (
                        f"{nome_risorsa} al {valore:.0f}% da oltre "
                        f"{sustain_minutes:.0f} minuti "
                        f"(soglia {soglia:.0f}%): il sistema è sotto "
                        "carico continuo"
                    )
            elif era_attivo and valore >= soglia - 5:
                da_quando = now
                dettaglio = (
                    f"{nome_risorsa} al {valore:.0f}%, ancora vicina "
                    f"alla soglia del {soglia:.0f}% dopo un periodo "
                    "di carico continuo"
                )
            gravita = GRAVITA_ALTA if valore >= 98 else GRAVITA_MEDIA
        elif risorsa == "disk":
            critica = max(float(disk_critical), soglia)
            if valore >= soglia or (era_attivo and valore >= soglia - 5):
                da_quando = now
                gravita = (
                    GRAVITA_ALTA if valore >= critica else GRAVITA_MEDIA
                )
                dettaglio = (
                    f"Disco pieno al {valore:.0f}% "
                    f"(soglia {soglia:.0f}%): libera spazio, ad "
                    "esempio vecchi backup o registrazioni"
                )
            else:
                gravita = GRAVITA_MEDIA
        else:  # temperature
            if valore >= soglia or (era_attivo and valore >= soglia - 5):
                da_quando = now
                gravita = (
                    GRAVITA_ALTA
                    if valore >= soglia + 10
                    else GRAVITA_MEDIA
                )
                dettaglio = (
                    f"Temperatura CPU {valore:.0f}°C "
                    f"(soglia {soglia:.0f}°C): controlla "
                    "ventilazione e raffreddamento"
                )
            else:
                gravita = GRAVITA_MEDIA

        if da_quando is None:
            active.pop(risorsa, None)
            continue
        active[risorsa] = True
        problems.append(
            _problema(
                f"system_resource:{risorsa}",
                TIPO_SYSTEM_RESOURCE,
                entity_id,
                f"Sistema: {nome_risorsa}",
                dettaglio,
                gravita,
                da_quando=da_quando,
            )
        )
    return problems, history


# ---------------------------------------------------------------------------
# Baseline persistente dei problemi (notifiche senza spam al riavvio)
# ---------------------------------------------------------------------------


def valuta_baseline(
    problems: list[dict[str, Any]],
    baseline: set[str] | None,
) -> tuple[list[dict[str, Any]], set[str], bool]:
    """Confronta i problemi correnti con la baseline salvata.

    Restituisce (problemi_nuovi, nuova_baseline, prima_scansione).
    - baseline None = prima scansione in assoluto: nessun problema e'
      "nuovo" (niente spam) e la baseline diventa l'insieme corrente.
    - Altrimenti sono nuovi solo i problemi la cui chiave non era
      nella baseline; la nuova baseline e' l'insieme corrente, cosi'
      i problemi risolti escono dalla baseline (se ricompaiono in
      futuro verranno rinotificati) e quelli noti restano muti anche
      dopo un riavvio.
    Il chiamante decide se adottare la nuova baseline per intero:
    se la notifica era attiva ma l'invio e' fallito, puo' tenere
    fuori le chiavi nuove per riprovare alla scansione successiva.
    """
    chiavi = {p["key"] for p in problems}
    if baseline is None:
        return [], chiavi, True
    nuovi = [p for p in problems if p["key"] not in baseline]
    return nuovi, chiavi, False


# ---------------------------------------------------------------------------
# Controllo backup (eta', copia fuori sistema, retention, emergency kit)
# ---------------------------------------------------------------------------
# Input normalizzato dal coordinator (manager backup HA + sensori
# backup, letti in modo difensivo: le API interne possono cambiare
# forma tra versioni, quindi qui arrivano solo dati gia' estratti):
# {
#   "disponibile": bool,           # manager backup leggibile
#   "backups": [{"date": iso|datetime, "agents": [agent_id, ...],
#                "protected": bool|None}],
#   "agenti": [agent_id, ...],     # posizioni note/configurate
#   "agenti_in_errore": [agent_id],  # posizioni non leggibili ora:
#                                  # limite di verifica, non un
#                                  # problema accertato
#   "retention": {"copies": int|None, "days": int|None} | None,
#   "ultimo_automatico_riuscito": iso|None,
#   "prossimo_automatico": iso|None,
#   "automatico_configurato": bool|None,   # None = non rilevabile
#   "evento_tipo": str|None,       # completed/in_progress/failed
#   "motivo_fallimento": str|None,
#   "protetti": bool|None,         # backup cifrati (se rilevabile)
# }
# Cio' che non e' rilevabile resta None e non genera problemi:
# nessuna diagnosi inventata. In particolare HA non espone se
# l'emergency kit e' stato scaricato: lo conferma l'utente nelle
# opzioni (emergency_kit_confirmed).

TIPO_BACKUP = "backup"

# Agent id delle posizioni locali (sul sistema stesso). Ogni altra
# posizione (Google Drive, cloud, NAS, rete) conta come copia fuori
# dal sistema: Home Doctor non puo' sapere se un NAS e' nella stessa
# stanza o altrove, quindi il dettaglio parla di "altra posizione".
_AGENTI_LOCALI = {"backup.local", "hassio.local"}


def _agente_locale(agent_id: Any) -> bool:
    agent_id = str(agent_id or "").strip().lower()
    return agent_id in _AGENTI_LOCALI or agent_id.endswith(".local")


def _eta_giorni(now: datetime.datetime, quando: Any) -> float | None:
    dt = _parse_dt(quando)
    if dt is None:
        return None
    return max(0.0, (now - dt).total_seconds() / 86400)


def _fmt_giorni(giorni: float) -> str:
    if giorni < 1:
        ore = int(giorni * 24)
        return "meno di un'ora fa" if ore < 1 else f"{ore} ore fa"
    interi = int(giorni)
    return "1 giorno fa" if interi == 1 else f"{interi} giorni fa"


def diagnostica_backup(
    info: dict[str, Any] | None, now: datetime.datetime
) -> dict[str, Any]:
    """Riepilogo onesto dello stato backup per sensore/pannello.

    Solo fatti rilevati; i campi non rilevabili restano None e
    "limiti" dichiara cosa non e' verificabile via API.
    """
    info = info or {}
    backups = [
        b for b in (info.get("backups") or []) if _parse_dt(b.get("date"))
    ]
    backups.sort(key=lambda b: _parse_dt(b["date"]), reverse=True)
    ultimo = backups[0] if backups else None
    ultimo_fuori = next(
        (
            b
            for b in backups
            if any(not _agente_locale(a) for a in (b.get("agents") or []))
        ),
        None,
    )
    agenti = [str(a) for a in (info.get("agenti") or []) if a]
    agenti_in_errore = [
        str(a) for a in (info.get("agenti_in_errore") or []) if a
    ]
    limiti = (
        "Home Assistant non espone se l'emergency kit e' stato "
        "scaricato ne' dove si trova fisicamente una posizione "
        "di rete: l'emergency kit va confermato nelle opzioni "
        "di Home Doctor."
    )
    if agenti_in_errore:
        limiti += (
            " Elenco parziale in questa scansione: posizione/i non "
            "leggibile/i: " + ", ".join(agenti_in_errore) + "."
        )
    return {
        "disponibile": bool(info.get("disponibile")),
        "numero_backup": len(backups) if info.get("disponibile") else None,
        "ultimo_backup": (
            _parse_dt(ultimo["date"]).isoformat() if ultimo else None
        ),
        "eta_ultimo_backup_giorni": (
            round(_eta_giorni(now, ultimo["date"]), 2) if ultimo else None
        ),
        "posizioni_ultimo_backup": (
            [str(a) for a in (ultimo.get("agents") or [])] if ultimo else []
        ),
        "ultima_copia_altra_posizione": (
            _parse_dt(ultimo_fuori["date"]).isoformat()
            if ultimo_fuori
            else None
        ),
        "posizioni_note": agenti,
        "agenti_in_errore": agenti_in_errore,
        "elenco_parziale": bool(agenti_in_errore),
        "retention": info.get("retention"),
        "ultimo_automatico_riuscito": info.get(
            "ultimo_automatico_riuscito"
        ),
        "prossimo_automatico": info.get("prossimo_automatico"),
        "automatico_configurato": info.get("automatico_configurato"),
        "backup_cifrati": info.get("protetti"),
        "limiti": limiti,
    }


def detect_backup_problems(
    info: dict[str, Any] | None,
    now: datetime.datetime,
    *,
    max_age_days: float = 3,
    offsite_required: bool = True,
    min_retention_copies: int = 0,
    emergency_kit_confirmed: bool = False,
) -> list[dict[str, Any]]:
    """Problemi backup integrati nel sistema problemi/notifiche.

    max_age_days 0 = controllo eta' disattivo. La retention genera
    un problema solo se rilevabile e sotto min_retention_copies
    (0 = solo diagnostica). L'emergency kit genera un promemoria
    lieve solo se i backup risultano cifrati e l'utente non ha
    confermato il download nelle opzioni.
    """
    info = info or {}
    problems: list[dict[str, Any]] = []

    def aggiungi(chiave: str, dettaglio: str, gravita: str,
                 da_quando: Any = None) -> None:
        problems.append(
            _problema(
                key=f"backup:{chiave}",
                tipo=TIPO_BACKUP,
                entity_id="backup.manager",
                nome="Backup",
                dettaglio=dettaglio,
                gravita=gravita,
                da_quando=_parse_dt(da_quando),
                entita=[],
            )
        )

    if not info.get("disponibile"):
        # Fallback sensori: se almeno l'ultimo automatico riuscito
        # e' noto si puo' giudicare l'eta'; altrimenti si dichiara
        # il limite invece di inventare uno stato.
        ultimo_auto = info.get("ultimo_automatico_riuscito")
        eta = _eta_giorni(now, ultimo_auto)
        if eta is None:
            aggiungi(
                "non_verificabile",
                "Stato dei backup non leggibile dall'API di Home "
                "Assistant: verifica in Impostazioni → Sistema → "
                "Backup, oppure disattiva il controllo backup nelle "
                "opzioni di Home Doctor",
                GRAVITA_BASSA,
            )
            return problems
        if max_age_days and eta > max_age_days:
            aggiungi(
                "vecchio",
                f"Ultimo backup automatico riuscito "
                f"{_fmt_giorni(eta)} (soglia {max_age_days:g} giorni); "
                "elenco completo dei backup non leggibile",
                GRAVITA_ALTA if eta > 2 * max_age_days else GRAVITA_MEDIA,
                da_quando=ultimo_auto,
            )
        return problems

    backups = [
        b for b in (info.get("backups") or []) if _parse_dt(b.get("date"))
    ]
    backups.sort(key=lambda b: _parse_dt(b["date"]), reverse=True)
    agenti_in_errore = [
        str(a) for a in (info.get("agenti_in_errore") or []) if a
    ]
    errori_esterni = [
        a for a in agenti_in_errore if not _agente_locale(a)
    ]

    if not backups:
        if agenti_in_errore:
            # Elenco vuoto ma posizioni non leggibili: non e' un
            # "nessun backup" accertato, e' un limite di verifica.
            aggiungi(
                "non_verificabile",
                "Elenco backup non leggibile per la/e posizione/i "
                + ", ".join(agenti_in_errore)
                + ": impossibile verificare se esistono copie. "
                "Controlla la posizione in Impostazioni → Sistema "
                "→ Backup (limite di verifica, non un backup "
                "mancante accertato)",
                GRAVITA_BASSA,
            )
        else:
            aggiungi(
                "assente",
                "Nessun backup presente: configura il backup automatico "
                "in Impostazioni → Sistema → Backup",
                GRAVITA_ALTA,
            )
    else:
        ultimo = backups[0]
        # L'eta' si giudica sull'evidenza piu' recente: elenco
        # copie o sensore ultimo automatico riuscito.
        eta = _eta_giorni(now, ultimo["date"])
        eta_auto = _eta_giorni(
            now, info.get("ultimo_automatico_riuscito"))
        if eta_auto is not None and (eta is None or eta_auto < eta):
            eta = eta_auto
        vecchio_segnalato = bool(
            max_age_days and eta is not None and eta > max_age_days
        )
        if vecchio_segnalato:
            aggiungi(
                "vecchio",
                f"Ultimo backup {_fmt_giorni(eta)} "
                f"(soglia {max_age_days:g} giorni): controlla che il "
                "backup automatico sia attivo e non stia fallendo"
                + (
                    "; elenco parziale, posizione/i non leggibile/i: "
                    + ", ".join(agenti_in_errore)
                    if agenti_in_errore else ""
                ),
                GRAVITA_ALTA if eta > 2 * max_age_days else GRAVITA_MEDIA,
                da_quando=ultimo["date"],
            )
        if offsite_required:
            fuori = [
                b
                for b in backups
                if any(
                    not _agente_locale(a) for a in (b.get("agents") or [])
                )
            ]
            if not fuori:
                if errori_esterni:
                    # La copia esterna potrebbe esistere sulla
                    # posizione non leggibile: limite, non problema
                    # accertato.
                    aggiungi(
                        "copia_esterna_non_verificabile",
                        "Copia fuori dal sistema non verificabile: "
                        "la/e posizione/i "
                        + ", ".join(errori_esterni)
                        + " non e' leggibile in questa scansione, "
                        "quindi la copia esterna potrebbe esistere. "
                        "Controlla in Impostazioni → Sistema → "
                        "Backup",
                        GRAVITA_BASSA,
                    )
                else:
                    aggiungi(
                        "solo_locale",
                        "I backup esistono solo sul sistema stesso: se il "
                        "disco si rompe li perdi insieme alla casa. "
                        "Aggiungi una posizione esterna (es. Google Drive "
                        "o NAS) in Impostazioni → Sistema → Backup",
                        GRAVITA_MEDIA,
                    )
            else:
                eta_fuori = _eta_giorni(now, fuori[0]["date"])
                # Se l'automatico scrive anche fuori dal sistema,
                # l'ultimo automatico riuscito e' evidenza anche
                # per l'eta' della copia esterna.
                if eta_auto is not None and any(
                    not _agente_locale(a)
                    for a in (info.get("agenti_automatici") or [])
                ) and (eta_fuori is None or eta_auto < eta_fuori):
                    eta_fuori = eta_auto
                if (
                    max_age_days
                    and not vecchio_segnalato
                    and eta_fuori is not None
                    and eta_fuori > max_age_days
                ):
                    if errori_esterni:
                        aggiungi(
                            "copia_esterna_non_verificabile",
                            "Ultima copia esterna leggibile "
                            f"{_fmt_giorni(eta_fuori)}, ma la/e "
                            "posizione/i "
                            + ", ".join(errori_esterni)
                            + " non e' leggibile in questa "
                            "scansione e potrebbe avere copie piu' "
                            "recenti: copia esterna non "
                            "verificabile. Controlla in "
                            "Impostazioni → Sistema → Backup",
                            GRAVITA_BASSA,
                            da_quando=fuori[0]["date"],
                        )
                    else:
                        aggiungi(
                            "copia_esterna_vecchia",
                            f"Ultima copia in una posizione diversa dal "
                            f"sistema {_fmt_giorni(eta_fuori)} "
                            f"(soglia {max_age_days:g} giorni): la copia "
                            "esterna non si sta aggiornando",
                            GRAVITA_MEDIA,
                            da_quando=fuori[0]["date"],
                        )

    if info.get("automatico_configurato") is False:
        aggiungi(
            "automatico_non_configurato",
            "Backup automatico non configurato: senza, i backup "
            "dipendono dalla memoria. Configuralo in Impostazioni "
            "→ Sistema → Backup",
            GRAVITA_MEDIA,
        )

    if str(info.get("evento_tipo") or "").lower() == "failed":
        motivo = str(info.get("motivo_fallimento") or "").strip()
        aggiungi(
            "automatico_fallito",
            "L'ultimo backup automatico e' fallito"
            + (f": {motivo[:200]}" if motivo else "")
            + ". Controlla Impostazioni → Sistema → Backup",
            GRAVITA_ALTA,
        )

    retention = info.get("retention") or {}
    copies = retention.get("copies")
    if (
        min_retention_copies
        and isinstance(copies, (int, float))
        and copies < min_retention_copies
    ):
        aggiungi(
            "retention_bassa",
            f"La retention conserva {int(copies)} copie di backup "
            f"automatico, sotto il minimo configurato "
            f"({int(min_retention_copies)}): un guasto scoperto "
            "tardi potrebbe non avere una copia sana a cui tornare",
            GRAVITA_BASSA,
        )

    if info.get("protetti") and not emergency_kit_confirmed:
        aggiungi(
            "emergency_kit",
            "I backup sono cifrati e non risulta confermato il "
            "download dell'emergency kit (Home Assistant non puo' "
            "verificarlo): scaricalo da Impostazioni → Sistema → "
            "Backup, conservalo fuori dal sistema e conferma nelle "
            "opzioni di Home Doctor. Senza kit, i backup cifrati "
            "non sono ripristinabili",
            GRAVITA_BASSA,
        )

    return problems


def estrai_retention(config: Any) -> dict[str, Any] | None:
    """Retention {copies, days} da una config backup gia' appiattita.

    Cerca in modo prudente nelle forme note (dict annidati con
    chiave "retention"); se non trova valori numerici restituisce
    None: retention non rilevabile, nessun dato inventato.
    """
    trovate: list[dict[str, Any]] = []

    def visita(node: Any, profondita: int) -> None:
        if profondita > 6:
            return
        if isinstance(node, dict):
            for chiave, valore in node.items():
                if str(chiave).lower() == "retention" and isinstance(
                    valore, dict
                ):
                    trovate.append(valore)
                visita(valore, profondita + 1)
        elif isinstance(node, (list, tuple)):
            for item in node:
                visita(item, profondita + 1)

    # La retention globale (chiave in cima alla config) vince su
    # quelle per-posizione; se e' vuota si ripiega su quelle.
    if isinstance(config, dict) and isinstance(
        config.get("retention"), dict
    ):
        trovate.append(config["retention"])
    visita(config, 0)
    for retention in trovate:
        copies = retention.get("copies")
        days = retention.get("days")
        copies = int(copies) if isinstance(copies, (int, float)) else None
        days = int(days) if isinstance(days, (int, float)) else None
        if copies is not None or days is not None:
            return {"copies": copies, "days": days}
    return None


# ---------------------------------------------------------------------------
# Setup guidato: configurazioni incomplete rilevabili
# ---------------------------------------------------------------------------
# Input: config entry ridotte a chiavi note (whitelist lato coordinator,
# mai segreti): [{domain,title,entry_id,disabled,state,config:{...}}].
# Output: voci checklist con stato ok/da_configurare/non_verificabile.
# Solo fatti leggibili da config entry: se una chiave non esiste nella
# config dell'integrazione non si inventa nulla.

TIPO_SETUP = "setup_incompleto"
TIPO_HEALTH = "health_check"

_NOMI_INTEGRAZIONI = {
    "appliance_monitor": "Appliance Monitor",
    "caleffi_code": "Caleffi CODE",
    "fracarro_defender": "Fracarro Defender",
    "giardino": "Giardino",
    "indici_energia": "Indici Energia",
    "jarvis_api": "Jarvis API",
    "jarvis_cards": "Jarvis Cards",
    "home_doctor": "Home Doctor",
    "serit_rifiuti": "Serit Rifiuti",
    "water_monitor": "Water Monitor",
}


def _voce_setup(key, categoria, titolo, dettaglio, stato, gravita,
                integrazione, azione):
    return {
        "key": key, "categoria": categoria, "titolo": titolo,
        "dettaglio": dettaglio, "stato": stato, "gravita": gravita,
        "integrazione": integrazione, "azione": azione,
    }


def _vuoto(valore: Any) -> bool:
    return valore is None or (isinstance(valore, (str, list, tuple, dict))
                              and not valore) or (
        isinstance(valore, str) and not valore.strip())


def setup_checklist(
    entries: list[dict[str, Any]],
    now: datetime.datetime,
    *,
    backup: dict[str, Any] | None = None,
    backup_controllo_attivo: bool = True,
) -> list[dict[str, Any]]:
    """Checklist configurazioni incomplete delle integrazioni note.

    Regole generiche (notify_service vuoto, notify_targets vuoti con
    notifiche attive) valgono per qualunque dominio che esponga quelle
    chiavi; regole specifiche solo dove la chiave e' nota e leggibile.
    """
    voci: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("disabled"):
            continue
        domain = str(entry.get("domain") or "")
        cfg = entry.get("config") or {}
        nome_int = _NOMI_INTEGRAZIONI.get(domain, entry.get("title") or domain)
        titolo_entry = entry.get("title") or nome_int
        eid = str(entry.get("entry_id") or domain)
        azione_cfg = (f"Impostazioni → Dispositivi e servizi → "
                      f"{nome_int} → Configura")

        # --- notify generico ---
        if "notify_service" in cfg:
            # Appliance: conta solo se qualche notifica e' attiva.
            attiva = True
            if domain == "appliance_monitor":
                attiva = any(cfg.get(k) for k in (
                    "notify_start", "notify_finish", "notify_enabled",
                    "notify_cold_alarm", "notify_utility_alarm",
                    "maintenance_reminder_notify"))
            if attiva:
                ok = not _vuoto(cfg.get("notify_service"))
                voci.append(_voce_setup(
                    f"setup:notify:{eid}", "notifiche",
                    f"{titolo_entry}: destinatario notifiche",
                    "Servizio notify configurato." if ok else
                    "Nessun servizio notify configurato: le notifiche "
                    "di questa integrazione non partono.",
                    "ok" if ok else "da_configurare",
                    GRAVITA_MEDIA, nome_int, azione_cfg))
        if cfg.get("notify_enabled") and "notify_targets" in cfg:
            ok = not _vuoto(cfg.get("notify_targets"))
            voci.append(_voce_setup(
                f"setup:notify_targets:{eid}", "notifiche",
                f"{titolo_entry}: destinatari notifiche",
                "Destinatari configurati." if ok else
                "Notifiche attive ma nessun destinatario scelto.",
                "ok" if ok else "da_configurare",
                GRAVITA_MEDIA, nome_int, azione_cfg))
        if domain == "jarvis_api" and cfg.get("notify_group_enabled"):
            ok = not _vuoto(cfg.get("notify_group_services"))
            voci.append(_voce_setup(
                f"setup:notify_group:{eid}", "notifiche",
                "Jarvis API: gruppo notifiche",
                "Gruppo con servizi configurati." if ok else
                "Gruppo notify attivo ma senza servizi: "
                "notify.<gruppo> non recapita a nessuno.",
                "ok" if ok else "da_configurare",
                GRAVITA_MEDIA, nome_int, azione_cfg))

        # --- Appliance Monitor ---
        if domain == "appliance_monitor" and \
                cfg.get("entry_kind") in (None, "appliance"):
            ok = bool(cfg.get("offline_alarm_enabled"))
            voci.append(_voce_setup(
                f"setup:offline:{eid}", "sensori",
                f"{titolo_entry}: allarme sensore offline",
                "Allarme offline attivo." if ok else
                "Allarme sensore offline spento: se il sensore di "
                "potenza/stato sparisce nessuno avvisa.",
                "ok" if ok else "da_configurare",
                GRAVITA_MEDIA, nome_int, azione_cfg))
            if _vuoto(cfg.get("energy_price_eur_kwh")):
                voci.append(_voce_setup(
                    f"setup:prezzo_kwh:{eid}", "tariffe",
                    f"{titolo_entry}: prezzo energia",
                    "Prezzo €/kWh non impostato: il costo del ciclo "
                    "non viene calcolato (facoltativo).",
                    "da_configurare", GRAVITA_BASSA, nome_int, azione_cfg))

        # --- Giardino: portata zone ---
        if domain == "giardino":
            for zona in cfg.get("zones") or []:
                if not isinstance(zona, dict):
                    continue
                nome_zona = zona.get("name") or zona.get("nome") or "Zona"
                portata = zona.get("flow_lpm")
                ok = isinstance(portata, (int, float)) and portata > 0
                voci.append(_voce_setup(
                    f"setup:portata:{eid}:{nome_zona}", "irrigazione",
                    f"Giardino — {nome_zona}: portata",
                    f"Portata {portata} l/min." if ok else
                    "Portata (l/min) non impostata: i litri erogati "
                    "non sono calcolabili per questa zona.",
                    "ok" if ok else "da_configurare",
                    GRAVITA_BASSA, nome_int,
                    "Plancia Giardino → configurazione zona"))

        # --- Indici Energia: scadenze tariffa ---
        if domain == "indici_energia":
            for chiave, etichetta in (
                    ("scadenza_tariffa_luce", "luce"),
                    ("scadenza_tariffa_gas", "gas")):
                valore = cfg.get(chiave)
                if _vuoto(valore):
                    voci.append(_voce_setup(
                        f"setup:{chiave}:{eid}", "tariffe",
                        f"Indici Energia: scadenza tariffa {etichetta}",
                        "Data di scadenza non impostata: nessun "
                        "promemoria prima del rinnovo.",
                        "da_configurare", GRAVITA_BASSA, nome_int,
                        azione_cfg))
                else:
                    scadenza = _parse_dt(valore)
                    scaduta = bool(scadenza and scadenza < now)
                    voci.append(_voce_setup(
                        f"setup:{chiave}:{eid}", "tariffe",
                        f"Indici Energia: scadenza tariffa {etichetta}",
                        (f"Scaduta il {str(valore)[:10]}: aggiorna la "
                         "data della nuova offerta." if scaduta else
                         f"Scade il {str(valore)[:10]}."),
                        "da_configurare" if scaduta else "ok",
                        GRAVITA_MEDIA if scaduta else GRAVITA_BASSA,
                        nome_int, azione_cfg))

    # --- Backup (dalla diagnostica gia' raccolta) ---
    if not backup_controllo_attivo:
        voci.append(_voce_setup(
            "setup:backup:controllo_spento", "backup",
            "Backup: controllo Home Doctor",
            "Il controllo backup di Home Doctor e' disattivato "
            "nelle opzioni.",
            "da_configurare", GRAVITA_MEDIA, "Home Doctor",
            "Impostazioni → Dispositivi e servizi → Home Doctor → "
            "Configura"))
    elif backup is not None:
        azione_backup = "Impostazioni → Sistema → Backup"
        automatico = backup.get("automatico_configurato")
        if not backup.get("disponibile"):
            if automatico is True:
                # I sensori provano l'automatico attivo: resta
                # non verificabile solo l'elenco copie/copia
                # esterna, non tutto lo stato backup.
                voci.append(_voce_setup(
                    "setup:backup:automatico", "backup",
                    "Backup: automatico",
                    "Backup automatico attivo (prossimo backup "
                    "programmato rilevato).",
                    "ok", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
                voci.append(_voce_setup(
                    "setup:backup:fuori_sistema", "backup",
                    "Backup: copia fuori dal sistema",
                    "Elenco copie non leggibile in questa "
                    "scansione: la copia fuori dal sistema "
                    "(es. Google Drive/NAS) non e' verificabile "
                    "ora, ma potrebbe esistere.",
                    "non_verificabile", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
            else:
                voci.append(_voce_setup(
                    "setup:backup:non_verificabile", "backup",
                    "Backup: stato",
                    "Stato backup non leggibile in questa scansione.",
                    "non_verificabile", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
        else:
            if automatico is False:
                voci.append(_voce_setup(
                    "setup:backup:automatico", "backup",
                    "Backup: automatico",
                    "Backup automatico non configurato/attivo.",
                    "da_configurare", GRAVITA_ALTA, "Home Doctor",
                    azione_backup))
            elif automatico is True:
                voci.append(_voce_setup(
                    "setup:backup:automatico", "backup",
                    "Backup: automatico", "Backup automatico attivo.",
                    "ok", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
            posizioni = backup.get("posizioni_note") or []
            fuori = backup.get("ultima_copia_altra_posizione")
            errori_esterni = [
                str(a)
                for a in (backup.get("agenti_in_errore") or [])
                if a and not _agente_locale(a)
            ]
            if posizioni and not fuori and errori_esterni:
                voci.append(_voce_setup(
                    "setup:backup:fuori_sistema", "backup",
                    "Backup: copia fuori dal sistema",
                    "Posizione/i non leggibile/i in questa "
                    "scansione (" + ", ".join(errori_esterni) +
                    "): la copia fuori dal sistema potrebbe "
                    "esistere, non e' verificabile ora.",
                    "non_verificabile", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
            elif posizioni and not fuori:
                voci.append(_voce_setup(
                    "setup:backup:fuori_sistema", "backup",
                    "Backup: copia fuori dal sistema",
                    "Nessuna copia fuori dal sistema (es. Google "
                    "Drive/NAS) rilevata: attiva la posizione nelle "
                    "impostazioni backup.",
                    "da_configurare", GRAVITA_MEDIA, "Home Doctor",
                    azione_backup))
            elif fuori:
                voci.append(_voce_setup(
                    "setup:backup:fuori_sistema", "backup",
                    "Backup: copia fuori dal sistema",
                    "Copia fuori dal sistema presente.",
                    "ok", GRAVITA_BASSA, "Home Doctor",
                    azione_backup))
    ordine = {"da_configurare": 0, "non_verificabile": 1, "ok": 2}
    voci.sort(key=lambda v: (ordine.get(v["stato"], 3),
                             _GRAVITA_ORDER.get(v["gravita"], 3),
                             v["titolo"]))
    return voci


def setup_problems(voci: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Problemi aggregati per integrazione dalle voci da configurare.

    Solo gravita' alta/media: le voci lievi restano nella checklist
    senza rumore in problemi/notifiche.
    """
    gruppi: dict[str, list[dict[str, Any]]] = {}
    for voce in voci:
        if voce["stato"] == "da_configurare" and \
                voce["gravita"] in (GRAVITA_ALTA, GRAVITA_MEDIA):
            gruppi.setdefault(voce["integrazione"], []).append(voce)
    problems = []
    for integrazione, gruppo in sorted(gruppi.items()):
        gravita = (GRAVITA_ALTA if any(
            v["gravita"] == GRAVITA_ALTA for v in gruppo)
            else GRAVITA_MEDIA)
        titoli = "; ".join(v["titolo"] for v in gruppo[:4])
        if len(gruppo) > 4:
            titoli += f"; e altre {len(gruppo) - 4}"
        problems.append(_problema(
            key=f"setup_incompleto:{integrazione}",
            tipo=TIPO_SETUP,
            entity_id="config_entry.setup",
            nome=f"{integrazione}: configurazione incompleta",
            dettaglio=f"{len(gruppo)} voci da configurare: {titoli}. "
                      "Dettaglio nella checklist setup di Home Doctor.",
            gravita=gravita, entita=[]))
    return problems


# ---------------------------------------------------------------------------
# Health check post-aggiornamento
# ---------------------------------------------------------------------------

_DOMINI_CRITICI = {"alarm_control_panel", "lock", "cover", "climate",
                   "camera", "automation"}


def health_check(
    states: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    *,
    known_entities: set[str] | None = None,
    dashboards: list[dict[str, Any]] | None = None,
    frontend: list[dict[str, Any]] | None = None,
    excluded_entities: set[str] | None = None,
) -> dict[str, Any]:
    """Verifica post-aggiornamento: sezioni con esito e dettaglio.

    dashboards: [{nome, config}] leggibili; frontend: [{domain, nome,
    manifest, const_version, resource_version, js_version}] rilevati
    dai file/resource. Cio' che non e' leggibile e' dichiarato in
    "limiti", mai inventato.
    """
    excluded = excluded_entities or set()
    critiche = [
        {"entity_id": s["entity_id"], "nome": _nome(s)}
        for s in states
        if s.get("state") == "unavailable"
        and s["entity_id"].split(".", 1)[0] in _DOMINI_CRITICI
        and s["entity_id"] not in excluded
        and not s.get("attributes", {}).get("restored")
    ]
    non_caricate = [
        {"domain": e.get("domain"), "titolo": e.get("title"),
         "stato": str(e.get("state") or "").split(".")[-1].lower()}
        for e in entries
        if not e.get("disabled")
        and e.get("source") != "ignore"
        and str(e.get("state") or "").split(".")[-1].lower()
        not in ("loaded", "")
    ]
    rotte_dashboard: list[dict[str, Any]] = []
    limiti: list[str] = []
    if dashboards is None:
        limiti.append("Dashboard non leggibili in questa scansione.")
    else:
        known = known_entities or {s["entity_id"] for s in states}
        for dash in dashboards:
            citate, _notify = extract_references(dash.get("config") or {})
            rotte = sorted(e for e in citate
                           if e not in known and e not in excluded)
            if rotte:
                rotte_dashboard.append({
                    "dashboard": dash.get("nome") or "Dashboard",
                    "entita": rotte})
        if not dashboards:
            limiti.append("Nessuna dashboard leggibile via Lovelace.")
    versioni: list[dict[str, Any]] = []
    if frontend is None:
        limiti.append("Versioni frontend non rilevabili.")
    else:
        for voce in frontend:
            rilevate = {k: voce.get(k) for k in (
                "manifest", "const_version", "resource_version",
                "js_version") if voce.get(k)}
            valori = set(rilevate.values())
            versioni.append({
                "domain": voce.get("domain"),
                "nome": voce.get("nome") or voce.get("domain"),
                "versioni": rilevate,
                "allineate": len(valori) <= 1,
            })
    sezioni = {
        "entita_critiche_unavailable": critiche,
        "componenti_non_caricati": non_caricate,
        "riferimenti_dashboard_rotti": rotte_dashboard,
        "versioni_frontend": versioni,
    }
    problemi = (
        len(critiche) + len(non_caricate)
        + sum(len(d["entita"]) for d in rotte_dashboard)
        + sum(1 for v in versioni if not v["allineate"]))
    return {"ok": problemi == 0, "problemi": problemi,
            "sezioni": sezioni, "limiti": limiti}


def health_problems(esito: dict[str, Any]) -> list[dict[str, Any]]:
    """Problemi aggregati dall'health check (senza duplicare gli errori
    integrazione, gia' segnalati da detect_integration_errors)."""
    sezioni = esito.get("sezioni") or {}
    problems: list[dict[str, Any]] = []
    critiche = sezioni.get("entita_critiche_unavailable") or []
    if critiche:
        nomi = ", ".join(c["nome"] for c in critiche[:5])
        problems.append(_problema(
            key="health:critiche_unavailable", tipo=TIPO_HEALTH,
            entity_id="config_entry.health_check",
            nome="Health check: entità critiche non disponibili",
            dettaglio=f"{len(critiche)} entità critiche unavailable "
                      f"ora: {nomi}"
                      + (f" e altre {len(critiche) - 5}"
                         if len(critiche) > 5 else ""),
            gravita=GRAVITA_ALTA,
            entita=[c["entity_id"] for c in critiche]))
    rotte = sezioni.get("riferimenti_dashboard_rotti") or []
    totale = sum(len(d["entita"]) for d in rotte)
    if totale:
        dettaglio = "; ".join(
            f"{d['dashboard']}: {', '.join(d['entita'][:4])}"
            for d in rotte[:3])
        problems.append(_problema(
            key="health:dashboard_rotte", tipo=TIPO_HEALTH,
            entity_id="config_entry.health_check",
            nome="Health check: riferimenti rotti nelle dashboard",
            dettaglio=f"{totale} entità citate ma inesistenti — "
                      f"{dettaglio}",
            gravita=GRAVITA_MEDIA, entita=[]))
    disallineate = [v for v in sezioni.get("versioni_frontend") or []
                    if not v.get("allineate")]
    for voce in disallineate:
        versioni = ", ".join(
            f"{k}={v}" for k, v in voce["versioni"].items())
        problems.append(_problema(
            key=f"health:versioni:{voce.get('domain')}",
            tipo=TIPO_HEALTH, entity_id="config_entry.health_check",
            nome=f"Health check: versioni frontend {voce.get('nome')}",
            dettaglio=f"Versioni non allineate ({versioni}): il "
                      "telefono può servire la card vecchia dalla cache.",
            gravita=GRAVITA_MEDIA, entita=[]))
    return problems


# ---------------------------------------------------------------------------
# Diagnostica guidata (fase 5)
# ---------------------------------------------------------------------------
# Ogni problema viene arricchito, in modo retrocompatibile (i campi
# storici restano identici), con:
#   guidance: spiegazione semplice, impatto, causa probabile prudente
#             e passi consigliati;
#   actions:  solo azioni sicure (apri la pagina giusta, ricontrolla,
#             ignora/ripristina). L'unica azione che tocca il sistema
#             e' la ricarica di un'integrazione gia' in errore di
#             avvio, sempre con conferma esplicita e rivalidata lato
#             server: niente installazioni, riavvii, spegnimenti o
#             rimozioni proposti dalla guida;
#   verify:   come verificare l'esito dopo l'azione.
# Le cause sono sempre formulate con prudenza ("potrebbe"): dai soli
# stati non si puo' sapere con certezza perche' qualcosa non va.

# Integrazioni di sistema/core: mai ricaricate dalla guida, anche se
# in errore (ricaricarle puo' interrompere Home Assistant stesso).
DOMINI_RICARICA_ESCLUSI = {
    "home_doctor", "hassio", "backup", "recorder", "history",
    "logbook", "frontend", "http", "websocket_api", "lovelace",
    "automation", "script", "scene", "person", "zone", "sun",
    "system_health", "diagnostics", "repairs", "energy",
    "marketplace", "analytics", "go2rtc",
}
# Ricarica sensata solo se l'integrazione non e' caricata per un
# errore di avvio: riprovare non puo' interrompere nulla che funzioni.
# migration_error/failed_unload esclusi: li' serve prima capire.
STATI_RICARICA_SICURA = {"setup_error", "setup_retry"}


def ricarica_integrazione_sicura(domain: Any, stato: Any) -> bool:
    """True solo per integrazioni non core gia' in errore di avvio."""
    dominio = str(domain or "").strip().lower()
    stato_norm = str(stato or "").split(".")[-1].lower()
    return bool(
        dominio
        and dominio not in DOMINI_RICARICA_ESCLUSI
        and stato_norm in STATI_RICARICA_SICURA
    )


# tipo -> (spiegazione, impatto, causa probabile, passi, verifica)
_GUIDA_TIPI: dict[str, tuple[str, str, str, tuple[str, ...], str]] = {
    TIPO_UNAVAILABLE: (
        "Home Assistant non riesce più a parlare con questo dispositivo.",
        "Finché resta così non puoi comandarlo né leggerne i valori, "
        "e le automazioni che lo usano possono non funzionare.",
        "Potrebbe essere spento, senza alimentazione o fuori dalla "
        "rete; potrebbe anche essersi bloccata la sua integrazione.",
        ("Controlla che il dispositivo sia acceso e alimentato.",
         "Se è a batteria o Wi-Fi, verifica batteria e copertura.",
         "Apri il dispositivo qui sotto per vedere cosa risulta."),
        "Dopo il controllo premi «Ricontrolla ora»: se il problema "
        "sparisce, il dispositivo è tornato raggiungibile.",
    ),
    TIPO_UNKNOWN: (
        "Il sensore esiste ma non sta riportando nessun valore.",
        "Le automazioni e le plance che usano questo valore possono "
        "mostrare dati mancanti o non scattare.",
        "Potrebbe non aver ancora inviato il primo valore, oppure il "
        "dispositivo o la sua integrazione potrebbero essere fermi.",
        ("Apri l'entità e guarda da quando non cambia.",
         "Verifica che il dispositivo sia acceso e raggiungibile.",
         "Se altri sensori dello stesso dispositivo sono fermi, "
         "controlla la sua integrazione."),
        "Premi «Ricontrolla ora» dopo qualche minuto: se il sensore "
        "riprende a riportare valori, il problema sparisce.",
    ),
    TIPO_GHOST: (
        "È il resto di una configurazione che non esiste più: "
        "l'entità è rimasta in elenco ma non è collegata a nulla.",
        "Non comanda niente: crea solo confusione in elenchi, "
        "plance e ricerche.",
        "Di solito resta dopo aver rimosso un'integrazione o un "
        "dispositivo senza ripulire le sue entità.",
        ("Apri l'elenco entità qui sotto.",
         "Cerca questa entità e rimuovila solo se sei sicuro che "
         "non serva più."),
        "Premi «Ricontrolla ora» dopo la rimozione: la segnalazione "
        "deve sparire.",
    ),
    TIPO_BATTERY: (
        "La batteria di questo dispositivo è quasi scarica.",
        "Se si esaurisce, il dispositivo smette di funzionare e "
        "potrebbe non segnalare più nulla.",
        "È il normale consumo: alcuni dispositivi consumano più "
        "in fretta se trasmettono spesso o sono lontani dal ricevitore.",
        ("Sostituisci o ricarica la batteria.",
         "Dopo la sostituzione aspetta che il nuovo livello arrivi."),
        "Premi «Ricontrolla ora»: con la batteria nuova il livello "
        "deve risultare alto e la segnalazione sparire.",
    ),
    TIPO_BATTERY_DRAINING: (
        "La batteria non è ancora scarica, ma sta calando più in "
        "fretta del solito.",
        "Al ritmo attuale potrebbe esaurirsi presto, lasciando il "
        "dispositivo spento senza preavviso.",
        "Potrebbe essere una batteria vecchia, oppure il dispositivo "
        "trasmette più spesso o è lontano dal ricevitore.",
        ("Prepara una batteria di ricambio.",
         "Se il calo continua, sostituiscila prima che si esaurisca."),
        "Ricontrolla tra qualche giorno: se il calo si ferma, la "
        "segnalazione sparisce da sola.",
    ),
    TIPO_AUTOMATION_UNAVAILABLE: (
        "Questa automazione non è caricata: in questo momento non "
        "può scattare.",
        "Tutto ciò che doveva fare da sola non avverrà finché non "
        "torna disponibile.",
        "Potrebbe esserci un errore nella sua configurazione o in "
        "qualcosa che usa (un'entità o un servizio mancante).",
        ("Apri l'automazione e controlla che sia completa.",
         "Se l'hai modificata di recente, ricontrolla l'ultima modifica."),
        "Premi «Ricontrolla ora»: se l'automazione torna caricata, "
        "la segnalazione sparisce.",
    ),
    TIPO_BROKEN_REFERENCE: (
        "L'automazione cita entità o destinatari che non esistono più.",
        "Quando scatta, le parti che puntano a ciò che manca non "
        "funzionano (o l'automazione si ferma).",
        "Di solito succede dopo aver rinominato o rimosso un "
        "dispositivo senza aggiornare le automazioni che lo usavano.",
        ("Apri l'automazione qui sotto.",
         "Correggi o rimuovi i riferimenti segnalati nel dettaglio."),
        "Premi «Ricontrolla ora» dopo la correzione: se non restano "
        "riferimenti rotti, la segnalazione sparisce.",
    ),
    TIPO_AUTOMATION_NEVER: (
        "Questa automazione non è mai scattata da quando esiste.",
        "Potrebbe non servire, oppure la condizione che la fa partire "
        "non si verifica mai: nel dubbio non sta facendo il suo lavoro.",
        "Potrebbe essere stagionale o di riserva, oppure trigger e "
        "condizioni potrebbero non verificarsi mai insieme.",
        ("Apri l'automazione e rileggi quando dovrebbe partire.",
         "Se non serve più, puoi disattivarla o rimuoverla tu."),
        "Il ricontrollo non la fa scattare: verifica alla prima "
        "occasione in cui dovrebbe partire davvero.",
    ),
    TIPO_AUTOMATION_STALE: (
        "Questa automazione non scatta da molto tempo.",
        "Se doveva lavorare in questo periodo, qualcosa non sta "
        "funzionando; se è stagionale, è tutto normale.",
        "Potrebbe essere stagionale (per esempio irrigazione in "
        "inverno), oppure un sensore o una condizione non si "
        "verificano più.",
        ("Apri l'automazione e controlla trigger e condizioni.",
         "Se è stagionale, ignorala fino alla stagione giusta."),
        "Il ricontrollo non la fa scattare: verifica alla prima "
        "occasione in cui dovrebbe partire davvero.",
    ),
    TIPO_INTEGRATION_ERROR: (
        "Questa integrazione non si è caricata correttamente.",
        "I suoi dispositivi ed entità possono mancare o non "
        "rispondere finché non torna a posto.",
        "Potrebbe essere un problema temporaneo di rete o del "
        "servizio collegato, oppure una configurazione da correggere: "
        "dai dati disponibili non si può sapere con certezza.",
        ("Apri la pagina dell'integrazione e leggi cosa segnala.",
         "Se ti chiede di accedere di nuovo o correggere qualcosa, "
         "fallo da lì."),
        "Dopo la correzione (o la ricarica, se proposta) premi "
        "«Ricontrolla ora»: se l'integrazione si carica, la "
        "segnalazione sparisce.",
    ),
    TIPO_INTEGRATION_UNUSED: (
        "Questa integrazione risulta configurata ma senza entità "
        "attive: sembra non servire più.",
        "Non fa danni, ma tiene in elenco entità residue e rende "
        "più difficile capire cosa è davvero in uso.",
        "Potrebbe essere stata disabilitata o sostituita da "
        "un'altra, oppure i suoi dispositivi non sono più presenti.",
        ("Apri la pagina dell'integrazione e verifica se la usi ancora.",
         "Rimuovila tu solo se sei sicuro che non serva più."),
        "Premi «Ricontrolla ora» dopo l'eventuale rimozione: la "
        "segnalazione deve sparire.",
    ),
    TIPO_MARKETPLACE_UNUSED: (
        "Questo pacchetto è installato ma non risulta usato.",
        "Occupa spazio e può confondere gli aggiornamenti, ma "
        "rimuoverlo senza verificare potrebbe togliere qualcosa "
        "che invece serve.",
        "Potrebbe essere un duplicato o un resto di una prova; "
        "la verifica è prudente, non una certezza.",
        ("Apri il pacchetto nel Marketplace e verifica cosa è.",
         "Rimuovilo solo se sei sicuro che non serva più."),
        "Premi «Ricontrolla ora» dopo l'eventuale rimozione: la "
        "segnalazione deve sparire.",
    ),
    TIPO_UPDATE_PENDING: (
        "C'è un aggiornamento pronto da un po' di tempo.",
        "Restare indietro può voler dire perdere correzioni e "
        "migliorie; aggiornare senza leggere le note può invece "
        "cambiare comportamenti a cui sei abituato.",
        "È normale rimandare: l'aggiornamento resta in attesa "
        "finché non decidi tu di installarlo.",
        ("Apri la pagina Aggiornamenti e leggi le note di rilascio.",
         "Installa tu quando hai un momento tranquillo: "
         "Home Doctor non aggiorna mai da solo."),
        "Dopo l'aggiornamento premi «Ricontrolla ora»: la "
        "segnalazione deve sparire.",
    ),
    TIPO_SYSTEM_RESOURCE: (
        "Una risorsa del sistema (processore, memoria, disco o "
        "temperatura) è oltre la soglia impostata.",
        "Home Assistant può diventare lento o, con disco pieno o "
        "temperatura alta, rischiare blocchi.",
        "Potrebbe essere un carico temporaneo, oppure qualcosa che "
        "consuma risorse in continuazione: serve guardare la scheda "
        "Sistema per capirlo.",
        ("Apri la scheda Sistema di Home Doctor o la pagina Sistema.",
         "Se è il disco, libera spazio (vecchi backup o registrazioni)."),
        "Premi «Ricontrolla ora» dopo qualche minuto: se il valore "
        "scende sotto soglia, la segnalazione sparisce.",
    ),
    TIPO_BACKUP: (
        "Qualcosa nei backup non è a posto, come dice il dettaglio.",
        "Senza una copia recente e fuori dal sistema, un guasto "
        "potrebbe farti perdere configurazione e storia della casa.",
        "Potrebbe essere una copia non riuscita, una posizione "
        "esterna non raggiungibile o una impostazione da completare.",
        ("Apri la pagina Backup e controlla copie e posizioni.",
         "Verifica che esista una copia recente anche fuori dal sistema."),
        "Premi «Ricontrolla ora» dopo la correzione: se i backup "
        "sono a posto, la segnalazione sparisce.",
    ),
    TIPO_SETUP: (
        "Una configurazione risulta incompleta, come dice il dettaglio.",
        "La funzione collegata può non lavorare del tutto (per "
        "esempio notifiche che non partono).",
        "Di solito manca un dato da scegliere nelle opzioni "
        "dell'integrazione.",
        ("Apri la scheda Setup di Home Doctor: ogni voce dice "
         "cosa manca e dove andare.",),
        "Premi «Ricontrolla ora» dopo aver completato la "
        "configurazione: la voce deve risultare a posto.",
    ),
    TIPO_HEALTH: (
        "Il controllo dopo gli aggiornamenti ha trovato qualcosa "
        "da guardare, come dice il dettaglio.",
        "A seconda del caso, plance o card possono mostrare dati "
        "mancanti o versioni vecchie.",
        "Di solito è un effetto collaterale di un aggiornamento o "
        "di una rimozione recente.",
        ("Apri la scheda Salute di Home Doctor per il dettaglio.",),
        "Premi «Ricontrolla ora» dopo la correzione: la "
        "segnalazione deve sparire.",
    ),
}

_GUIDA_GENERICA = (
    "Home Doctor ha rilevato qualcosa che non va, come dice il dettaglio.",
    "L'impatto dipende dal caso: apri l'elemento segnalato per capirlo.",
    "Dai dati disponibili non si può stabilire la causa con certezza.",
    ("Apri l'elemento segnalato qui sotto e guarda cosa risulta.",),
    "Premi «Ricontrolla ora» dopo la correzione: se è a posto, "
    "la segnalazione sparisce.",
)


def _azione_guida(
    azione_id: str,
    label: str,
    kind: str,
    target: Any = None,
    requires_confirmation: bool = False,
) -> dict[str, Any]:
    azione: dict[str, Any] = {
        "id": azione_id,
        "label": label,
        "kind": kind,
        "safe": True,
        "requires_confirmation": bool(requires_confirmation),
    }
    if target:
        azione["target"] = str(target)
    return azione


def _azioni_guida(problema: dict[str, Any]) -> list[dict[str, Any]]:
    """Azioni sicure per un problema, in ordine consigliato."""
    tipo = str(problema.get("tipo") or "")
    chiave = str(problema.get("key") or "")
    entity_id = str(problema.get("entity_id") or "")
    azioni: list[dict[str, Any]] = []
    visti: set[tuple[str, str]] = set()

    def aggiungi(azione: dict[str, Any]) -> None:
        firma = (azione["kind"], azione.get("target", ""))
        if firma not in visti:
            visti.add(firma)
            azioni.append(azione)

    entita_reale = bool(
        entity_id and "." in entity_id
        and not entity_id.startswith("config_entry.")
    )
    if tipo in (TIPO_AUTOMATION_UNAVAILABLE, TIPO_AUTOMATION_NEVER,
                TIPO_AUTOMATION_STALE, TIPO_BROKEN_REFERENCE):
        if problema.get("automation_id") or entita_reale:
            aggiungi(_azione_guida(
                "open_automation", "Apri automazione", "open_automation",
                problema.get("automation_id") or entity_id))
        else:
            aggiungi(_azione_guida(
                "open_page", "Apri automazioni", "open_page",
                "/config/automation"))
    elif tipo == TIPO_BACKUP:
        aggiungi(_azione_guida(
            "open_page", "Apri Backup", "open_page", "/config/backup"))
    elif tipo == TIPO_UPDATE_PENDING:
        aggiungi(_azione_guida(
            "open_page", "Apri Aggiornamenti", "open_page",
            "/config/updates"))
        if entita_reale:
            aggiungi(_azione_guida(
                "open_entity", "Apri entità", "open_entity", entity_id))
    elif tipo == TIPO_GHOST:
        aggiungi(_azione_guida(
            "open_page", "Apri elenco entità", "open_page",
            "/config/entities"))
    elif tipo == TIPO_SETUP:
        aggiungi(_azione_guida(
            "open_panel_tab", "Apri scheda Setup", "open_panel_tab",
            "setup"))
        aggiungi(_azione_guida(
            "open_page", "Apri integrazioni", "open_page",
            "/config/integrations"))
    elif tipo == TIPO_HEALTH:
        aggiungi(_azione_guida(
            "open_panel_tab", "Apri scheda Salute", "open_panel_tab",
            "salute"))
        if chiave.startswith("health:dashboard"):
            aggiungi(_azione_guida(
                "open_page", "Apri plance", "open_page",
                "/config/lovelace/dashboards"))
        elif chiave.startswith("health:versioni"):
            aggiungi(_azione_guida(
                "open_page", "Apri integrazioni", "open_page",
                "/config/integrations"))
    elif tipo == TIPO_SYSTEM_RESOURCE:
        aggiungi(_azione_guida(
            "open_panel_tab", "Apri scheda Sistema", "open_panel_tab",
            "sistema"))
        if entita_reale:
            aggiungi(_azione_guida(
                "open_entity", "Apri sensore", "open_entity", entity_id))
    elif tipo == TIPO_MARKETPLACE_UNUSED:
        if problema.get("marketplace_repository"):
            aggiungi(_azione_guida(
                "open_marketplace", "Apri nel Marketplace",
                "open_marketplace", problema["marketplace_repository"]))
        if entita_reale:
            aggiungi(_azione_guida(
                "open_entity", "Apri entità", "open_entity", entity_id))
    elif tipo in (TIPO_INTEGRATION_ERROR, TIPO_INTEGRATION_UNUSED):
        dominio = problema.get("integration_domain")
        aggiungi(_azione_guida(
            "open_integration", "Apri integrazione", "open_integration",
            f"/config/integrations/integration/{dominio}"
            if dominio else "/config/integrations"))
    else:
        # Dispositivi/sensori e tipi sconosciuti: dispositivo se noto,
        # altrimenti entità; integrazione collegata se nota davvero.
        if problema.get("device_id"):
            aggiungi(_azione_guida(
                "open_device", "Apri dispositivo", "open_device",
                problema["device_id"]))
        elif entita_reale:
            aggiungi(_azione_guida(
                "open_entity", "Apri entità", "open_entity", entity_id))
        dominio = problema.get("integration_domain")
        if dominio and tipo in (TIPO_UNAVAILABLE, TIPO_UNKNOWN):
            aggiungi(_azione_guida(
                "open_integration", "Apri integrazione", "open_integration",
                f"/config/integrations/integration/{dominio}"))

    # Ricarica: solo integrazione gia' in errore di avvio, non core,
    # con conferma esplicita. Il backend rivalida tutto al momento
    # della chiamata (permessi admin, problema ancora presente).
    if (
        tipo == TIPO_INTEGRATION_ERROR
        and problema.get("config_entry_id")
        and ricarica_integrazione_sicura(
            problema.get("integration_domain"),
            problema.get("integration_state"),
        )
    ):
        aggiungi(_azione_guida(
            "reload_integration", "Ricarica integrazione",
            "reload_integration", problema["config_entry_id"],
            requires_confirmation=True))

    aggiungi(_azione_guida(
        "recheck", "Ricontrolla ora", "recheck"))
    aggiungi(_azione_guida(
        "ignore", "Ignora", "ignore"))
    return azioni


def arricchisci_problemi(
    problems: list[dict[str, Any]],
    contesto_entita: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Aggiunge guidance/actions/verify a ogni problema (copie nuove).

    contesto_entita: {entity_id: {device_id, config_entry_id,
    integration_domain}} dal registry, per aprire dispositivo e
    integrazione giusti anche quando il rilevatore non li conosceva.
    I campi storici non vengono toccati: chi legge solo quelli
    continua a funzionare come prima.
    """
    contesto_entita = contesto_entita or {}
    arricchiti: list[dict[str, Any]] = []
    for problema in problems:
        nuovo = dict(problema)
        contesto = contesto_entita.get(str(nuovo.get("entity_id") or ""))
        if contesto:
            for campo in ("device_id", "config_entry_id",
                          "integration_domain"):
                if not nuovo.get(campo) and contesto.get(campo):
                    nuovo[campo] = str(contesto[campo])
        spiegazione, impatto, causa, passi, verifica = _GUIDA_TIPI.get(
            str(nuovo.get("tipo") or ""), _GUIDA_GENERICA)
        nuovo["guidance"] = {
            "summary": spiegazione,
            "impact": impatto,
            "likely_cause": causa,
            "steps": list(passi),
        }
        nuovo["actions"] = _azioni_guida(nuovo)
        nuovo["verify"] = {
            "label": "Verifica dopo l'azione",
            "description": verifica,
            "action_id": "recheck",
        }
        arricchiti.append(nuovo)
    return arricchiti
