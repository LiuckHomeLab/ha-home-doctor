"""Disinstallazione pacchetti Marketplace dai problemi Home Doctor.

Usa i comandi websocket interni del Marketplace (HA 2026.11+, ex
HACS): `marketplace/repositories/list` per risolvere owner/repo
nell'id numerico del repository installato e
`marketplace/repository/uninstall` per rimuoverlo. Stesso ponte
interno gia' usato da Jarvis API; qui resta dentro Home Doctor per
non dipendere da un'altra integrazione.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)


def resolve_installed_repository_id(
    repositories: list[dict[str, Any]], full_name: str
) -> str:
    """Id del repository installato con quel owner/repo (uno solo)."""
    wanted = str(full_name or "").strip().lower()
    matches = [
        repo
        for repo in repositories or []
        if repo.get("installed")
        and str(repo.get("full_name") or "").lower() == wanted
        and repo.get("id") is not None
    ]
    if not matches:
        raise HomeAssistantError(
            f"{full_name} non risulta installato nel Marketplace"
        )
    if len(matches) > 1:
        raise HomeAssistantError(
            f"Più voci installate per {full_name}: "
            "rimuovila dal Marketplace per scegliere quella giusta"
        )
    return str(matches[0]["id"])


class _WsConnection:
    """Connessione websocket finta per invocare un handler interno."""

    def __init__(self, user: Any) -> None:
        self.user = user
        self.result: Any = None
        self.error: Any = None
        self._done = asyncio.Event()

    def send_result(self, msg_id: int, result: Any = None) -> None:
        self.result = result
        self._done.set()

    def send_error(self, msg_id: int, code: str, message: str) -> None:
        self.error = {"code": code, "message": message}
        self._done.set()

    def send_message(self, message: Any) -> None:
        if isinstance(message, dict) and message.get("type") == "result":
            if message.get("success"):
                self.result = message.get("result")
            else:
                self.error = message.get("error")
            self._done.set()

    async def wait(self, timeout: float = 60) -> None:
        await asyncio.wait_for(self._done.wait(), timeout)


async def _async_marketplace_command(
    hass: HomeAssistant, user: Any, command: str, **params: Any
) -> Any:
    from homeassistant.components import websocket_api

    handlers = hass.data.get(websocket_api.DOMAIN) or {}
    handler = handlers.get(command)
    if isinstance(handler, (tuple, list)):
        handler = handler[0] if handler else None
    if handler is None:
        raise HomeAssistantError(
            "Marketplace non disponibile su questa Home Assistant"
        )
    msg = {"id": 1, "type": command, **params}
    conn = _WsConnection(user)
    result = handler(hass, conn, msg)
    if inspect.isawaitable(result):
        await result
    if conn.error is None and conn.result is None:
        try:
            await conn.wait()
        except TimeoutError as err:
            raise HomeAssistantError(
                f"Marketplace non ha risposto ({command})"
            ) from err
    if conn.error is not None:
        message = (
            conn.error.get("message")
            if isinstance(conn.error, dict)
            else str(conn.error)
        )
        raise HomeAssistantError(f"Marketplace: {message}")
    return conn.result


async def async_uninstall_repository(
    hass: HomeAssistant, user: Any, full_name: str
) -> None:
    """Rimuove il pacchetto installato owner/repo dal Marketplace."""
    repositories = await _async_marketplace_command(
        hass, user, "marketplace/repositories/list"
    )
    repository_id = resolve_installed_repository_id(
        repositories if isinstance(repositories, list) else [],
        full_name,
    )
    _LOGGER.info(
        "Home Doctor: disinstallo %s (id %s) dal Marketplace",
        full_name,
        repository_id,
    )
    await _async_marketplace_command(
        hass,
        user,
        "marketplace/repository/uninstall",
        repository=repository_id,
    )
