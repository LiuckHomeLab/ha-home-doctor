"""Logica pura di rilevamento problemi (testabile senza Home Assistant).

Input: lista di dict con entity_id, state, attributes e opzionalmente
last_changed / created_at (datetime o ISO), device_id, device_name.
Output: lista di problemi (dict) e mappa first_seen aggiornata.
"""

from __future__ import annotations

import datetime
from typing import Any

# Tipi di problema
TIPO_UNAVAILABLE = "unavailable"
TIPO_UNKNOWN = "unknown"
TIPO_GHOST = "ghost"
TIPO_BATTERY = "battery_low"
TIPO_AUTOMATION_UNAVAILABLE = "automation_unavailable"
TIPO_AUTOMATION_NEVER = "automation_never_run"
TIPO_AUTOMATION_STALE = "automation_stale"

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
) -> dict[str, Any]:
    return {
        "key": key,
        "tipo": tipo,
        "entity_id": entity_id,
        "nome": nome,
        "dettaglio": dettaglio,
        "gravita": gravita,
        "da_quando": da_quando.isoformat() if da_quando else None,
        "dispositivo": dispositivo,
        "entita": entita or [entity_id],
    }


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
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Rileva i problemi dagli stati correnti.

    first_seen mappa "unavailable:<entity_id>"/"unknown:<entity_id>" alla
    prima osservazione in quello stato (ISO). Viene aggiornata e ripulita
    dalle entita' tornate normali.
    """
    excluded_entities = excluded_entities or set()
    excluded_domains = excluded_domains or set()
    first_seen = dict(first_seen or {})
    problems: list[dict[str, Any]] = []

    def esclusa(entity_id: str) -> bool:
        return (
            entity_id in excluded_entities
            or entity_id.split(".", 1)[0] in excluded_domains
        )

    # --- unavailable / unknown con persistenza first_seen ---
    soglia = datetime.timedelta(hours=unavailable_hours)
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
        if now - da_quando >= soglia:
            candidati[tipo].append({**state, "_da_quando": da_quando})

    # Ripulisci first_seen delle entita' tornate normali.
    first_seen = {k: v for k, v in first_seen.items() if k in visti_ora}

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
        if attrs.get("device_class") == "battery":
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
