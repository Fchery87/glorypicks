"""Deriv market-data adapter for historical candles and health checks.

Deriv market data needs no account token, only a free app id. The WebSocket is
created through an injectable factory so tests never contact a live endpoint.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, cast

import websockets

from app.adapters import deriv_symbols
from app.adapters.base import ProviderAdapter
from app.models import AssetClass, Candle, Interval

logger = logging.getLogger(__name__)

DEFAULT_WS_URL = "wss://ws.derivws.com/websockets/v3"

# Deriv's allowed candle granularities in seconds. W1 and MO1 are deliberately
# absent: substituting the daily granularity would misrepresent the interval.
_GRANULARITY: dict[Interval, int] = {
    Interval.M1: 60,
    Interval.M5: 300,
    Interval.M15: 900,
    Interval.M30: 1800,
    Interval.H1: 3600,
    Interval.H2: 7200,
    Interval.H4: 14400,
    Interval.D1: 86400,
}


class DerivSocket(Protocol):
    """The small part of a WebSocket client the adapter depends on."""

    async def send(self, message: str) -> None: ...

    async def recv(self) -> str: ...

    async def close(self) -> None: ...


SocketFactory = Callable[[str], Awaitable[DerivSocket]]


class DerivSocketError(Exception):
    """The socket could not deliver a request or a reply."""


class DerivReplyError(Exception):
    """Deriv reported an error for a request."""


def _default_socket_factory(app_id: str) -> SocketFactory:
    """Build the real socket factory, adding the app id to the endpoint URL."""

    async def connect(url: str) -> DerivSocket:
        separator = "&" if "?" in url else "?"
        target = f"{url}{separator}app_id={app_id}" if app_id else url
        return cast(DerivSocket, await websockets.connect(target))

    return connect


class DerivAdapter(ProviderAdapter):
    """Fetch Deriv OHLC candles over a WebSocket and report its health."""

    def __init__(
        self,
        app_id: str,
        ws_url: str = DEFAULT_WS_URL,
        socket_factory: SocketFactory | None = None,
        request_timeout: float = 30.0,
    ) -> None:
        """Initialize the adapter with a free app id and optional socket factory."""
        super().__init__(app_id)
        self.app_id = app_id
        self.ws_url = ws_url
        self.request_timeout = request_timeout
        self._socket_factory = socket_factory or _default_socket_factory(app_id)
        self._socket: DerivSocket | None = None
        self._req_id = 0

    def supports_asset_class(self, asset_class: AssetClass) -> bool:
        """Deriv covers forex, crypto and indices in this integration."""
        return asset_class in (AssetClass.FOREX, AssetClass.CRYPTO, AssetClass.INDEX)

    async def get_historical_data(
        self, symbol: str, interval: Interval, limit: int = 200
    ) -> list[Candle]:
        """Fetch candles for a mapped symbol, or return an empty list."""
        deriv_symbol = deriv_symbols.map_symbol(symbol)
        if deriv_symbol is None:
            logger.info("No Deriv symbol is mapped for %s", symbol)
            return []
        granularity = _GRANULARITY.get(interval)
        if granularity is None:
            logger.info("Deriv has no granularity for interval %s", interval.value)
            return []

        request: dict[str, Any] = {
            "ticks_history": deriv_symbol,
            "style": "candles",
            "granularity": granularity,
            "count": limit,
            "end": "latest",
            "app_id": self.app_id,
        }
        try:
            reply = await self._request(request)
        except DerivSocketError as exc:
            logger.warning("Deriv socket failed for %s: %s", symbol, exc)
            await self._discard_socket()
            return []
        except Exception as exc:
            logger.warning("Deriv history failed for %s: %s", symbol, exc)
            return []
        return _candles_from_reply(reply)

    async def check_health(self) -> tuple[bool, str | None]:
        """Ping Deriv and report whether it replied successfully."""
        try:
            reply = await self._request({"ping": 1})
        except DerivSocketError as exc:
            await self._discard_socket()
            return False, str(exc) or exc.__class__.__name__
        except Exception as exc:
            return False, str(exc) or exc.__class__.__name__
        if reply.get("msg_type") != "ping":
            return False, "unexpected reply to ping"
        return True, None

    async def close(self) -> None:
        """Release the WebSocket, if one is open."""
        socket = self._socket
        self._socket = None
        if socket is None:
            return
        try:
            await socket.close()
        except Exception as exc:
            logger.warning("Failed to close Deriv socket: %s", exc)

    async def _connect(self) -> DerivSocket:
        """Return the open socket, connecting on first use."""
        if self._socket is None:
            self._socket = await self._socket_factory(self.ws_url)
        return self._socket

    async def _discard_socket(self) -> None:
        """Drop a failed socket so the next request reconnects."""
        socket = self._socket
        self._socket = None
        if socket is None:
            return
        try:
            await socket.close()
        except Exception as exc:
            logger.debug("Failed to close a failed Deriv socket: %s", exc)

    def _next_req_id(self) -> int:
        """Allocate a request id unique for the lifetime of this adapter."""
        self._req_id += 1
        return self._req_id

    async def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Send one request and wait for the reply carrying the same req_id."""
        request = {**payload, "req_id": self._next_req_id()}
        try:
            async with asyncio.timeout(self.request_timeout):
                socket = await self._connect()
                await socket.send(json.dumps(request))
                while True:
                    raw = await socket.recv()
                    try:
                        reply = json.loads(raw)
                    except json.JSONDecodeError as exc:
                        raise DerivSocketError(f"invalid Deriv reply: {exc}") from exc
                    if not isinstance(reply, dict) or reply.get("req_id") != request["req_id"]:
                        continue
                    error = reply.get("error")
                    if error is not None:
                        message = error.get("message") if isinstance(error, dict) else str(error)
                        raise DerivReplyError(message or "Deriv reported an error")
                    return reply
        except (DerivSocketError, DerivReplyError):
            raise
        except Exception as exc:
            raise DerivSocketError(str(exc) or exc.__class__.__name__) from exc


def _candles_from_reply(reply: dict[str, Any]) -> list[Candle]:
    """Map Deriv's {epoch, open, high, low, close} candles to Candle objects."""
    raw_candles = reply.get("candles")
    if not isinstance(raw_candles, list):
        return []

    candles: list[Candle] = []
    for entry in raw_candles:
        if not isinstance(entry, dict):
            continue
        try:
            candles.append(
                Candle(
                    t=int(entry["epoch"]),
                    o=float(entry["open"]),
                    h=float(entry["high"]),
                    l=float(entry["low"]),
                    c=float(entry["close"]),
                    v=0.0,  # Deriv candles carry no volume.
                )
            )
        except (KeyError, TypeError, ValueError):
            logger.warning("Skipping malformed Deriv candle: %s", entry)
            continue
    candles.sort(key=lambda candle: candle.t)
    return candles
