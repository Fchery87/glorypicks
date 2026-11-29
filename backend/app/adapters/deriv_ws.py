"""Multiplexed Deriv WebSocket client for live price ticks.

One connection serves every GloryPicks symbol in this process. Each upstream
request carries a distinct ``req_id``; accepted subscriptions record Deriv's
``subscription.id`` so the last unsubscribe can send ``forget``. The socket is
closed only once no subscriptions remain and is rebuilt on the next subscribe.

The connection is injectable at ``socket_factory`` so tests never contact
Deriv. Vendors' errors are logged and skipped, never mistaken for prices.
"""

import asyncio
import inspect
import json
import logging
import math
from collections.abc import Awaitable, Callable, Iterable
from typing import Any
from urllib.parse import quote

import websockets

from app.adapters import deriv_symbols
from app.config import settings
from app.models import DataSource

logger = logging.getLogger(__name__)

PriceCallback = Callable[[dict[str, Any]], Awaitable[None]]
SocketFactory = Callable[..., Awaitable[Any]]


def reverse_map_symbol(deriv_symbol: str) -> str | None:
    """Translate a Deriv identifier back into a GloryPicks symbol."""
    for gp_symbol, (candidate, _kind) in deriv_symbols.SYMBOL_MAP.items():
        if candidate == deriv_symbol:
            return gp_symbol
    return None


def source_for_symbol(symbol: str) -> DataSource:
    """Label a mapped symbol's ticks as real or synthetic market data."""
    if deriv_symbols.classify(symbol) == "synthetic":
        return "deriv_synthetic"
    return "deriv"


def error_detail(payload: dict[str, Any]) -> str:
    """Extract a human-readable reason from a Deriv error response."""
    error = payload.get("error")
    if isinstance(error, dict):
        return str(error.get("message", error))
    return str(error)


async def _open_socket(factory: SocketFactory, uri: str) -> Any:
    """Call an injected socket factory, with or without a URI parameter."""
    parameters: Iterable[inspect.Parameter]
    try:
        parameters = inspect.signature(factory).parameters.values()
    except (TypeError, ValueError):
        parameters = ()
    takes_uri = any(
        parameter.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.VAR_POSITIONAL,
        )
        for parameter in parameters
    )
    if takes_uri:
        return await factory(uri)
    return await factory()


class DerivWebSocketClient:
    """One shared Deriv socket with per-symbol subscription bookkeeping."""

    def __init__(
        self,
        socket_factory: SocketFactory | None = None,
        *,
        app_id: str | None = None,
        url: str | None = None,
        response_timeout: float = 5.0,
    ) -> None:
        """Create a client; no socket is opened until ``subscribe``."""
        self.socket_factory = socket_factory
        self.app_id = settings.DERIV_APP_ID if app_id is None else app_id
        self.url = settings.DERIV_WS_URL if url is None else url
        self.response_timeout = response_timeout
        self._socket: Any | None = None
        self._listen_task: asyncio.Task[None] | None = None
        self._subscriptions: dict[str, str | int] = {}
        self._subscribers: dict[str, list[PriceCallback]] = {}
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._lock = asyncio.Lock()
        self._next_req_id = 0

    @property
    def socket(self) -> Any | None:
        """Expose the current upstream socket for tests and diagnostics."""
        return self._socket

    @property
    def connected(self) -> bool:
        """Report whether a live socket is held."""
        return self._socket is not None

    @property
    def subscription_ids(self) -> dict[str, str | int]:
        """Return Deriv subscription ids keyed by GloryPicks symbol."""
        return dict(self._subscriptions)

    def subscriber_count(self, symbol: str) -> int:
        """Return how many local subscribers a symbol still has."""
        return len(self._subscribers.get(deriv_symbols.normalize(symbol), ()))

    def _uri(self) -> str:
        """Build the configured endpoint URI with the app id in the query string."""
        if not self.app_id or "app_id=" in self.url:
            return self.url
        separator = "&" if "?" in self.url else "?"
        return f"{self.url}{separator}app_id={quote(self.app_id, safe='')}"

    def _next_request_id(self) -> int:
        """Issue a process-wide unique request id."""
        self._next_req_id += 1
        return self._next_req_id

    async def connect(self) -> bool:
        """Open the shared socket once, or report an existing one as ready."""
        if self._socket is not None:
            return True
        try:
            if self.socket_factory is not None:
                self._socket = await _open_socket(self.socket_factory, self._uri())
            else:
                self._socket = await websockets.connect(self._uri())
        except Exception as exc:
            logger.error("Deriv WebSocket connection error: %s", exc)
            self._socket = None
            return False
        self._listen_task = asyncio.create_task(self._listen())
        logger.info("Deriv WebSocket connected")
        return True

    async def subscribe(self, symbol: str, callback: PriceCallback) -> bool:
        """Subscribe to one symbol, reusing the shared socket when possible."""
        deriv_symbol = deriv_symbols.map_symbol(symbol)
        if deriv_symbol is None:
            logger.warning("No Deriv symbol is mapped for %s; not subscribing", symbol)
            return False
        # Serialise subscribe/unsubscribe so concurrent clients cannot create
        # two upstream subscriptions or overwrite one another's callback.
        async with self._lock:
            gp_symbol = deriv_symbols.normalize(symbol)
            if not await self.connect():
                return False
            if gp_symbol in self._subscriptions:
                self._subscribers.setdefault(gp_symbol, []).append(callback)
                return True

            req_id = self._next_request_id()
            reply: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
            self._pending[req_id] = reply
            try:
                await self._send({"ticks": deriv_symbol, "subscribe": 1, "req_id": req_id})
                response = await asyncio.wait_for(reply, timeout=self.response_timeout)
            except Exception as exc:
                logger.error("Deriv subscription for %s failed: %s", symbol, exc)
                return False
            finally:
                self._pending.pop(req_id, None)

            if response.get("msg_type") == "error" or "error" in response:
                logger.error(
                    "Deriv rejected subscription for %s: %s", symbol, error_detail(response)
                )
                return False
            subscription = response.get("subscription")
            subscription_id = subscription.get("id") if isinstance(subscription, dict) else None
            # Live Deriv returns a UUID string; older fixtures used integers.
            if not isinstance(subscription_id, (str, int)) or not str(subscription_id).strip():
                logger.error("Deriv subscription for %s carried no id", symbol)
                return False
            self._subscriptions[gp_symbol] = subscription_id
            self._subscribers[gp_symbol] = [callback]
            logger.info("Subscribed to Deriv ticks for %s", gp_symbol)
            # The first subscribe reply is itself a tick. It arrived before the
            # callback was registered, so deliver it now rather than dropping it.
            if "tick" in response:
                await self._handle_tick(response)
            return True

    async def unsubscribe(self, symbol: str) -> None:
        """Drop one local subscriber; forget and close only when truly empty."""
        async with self._lock:
            gp_symbol = deriv_symbols.normalize(symbol)
            subscribers = self._subscribers.get(gp_symbol)
            if not subscribers:
                return
            subscribers.pop()
            if subscribers:
                return
            del self._subscribers[gp_symbol]
            subscription_id = self._subscriptions.pop(gp_symbol, None)
            if subscription_id is None:
                return
            if self._socket is not None:
                req_id = self._next_request_id()
                try:
                    await self._send({"forget": subscription_id, "req_id": req_id})
                except Exception as exc:
                    logger.warning("Deriv forget for %s failed: %s", gp_symbol, exc)
            if not self._subscriptions:
                await self.close()

    async def close(self) -> None:
        """Release the socket and all local subscription bookkeeping."""
        listen_task = self._listen_task
        socket = self._socket
        self._listen_task = None
        self._socket = None
        self._reset_state()
        if listen_task is not None:
            listen_task.cancel()
            try:
                await listen_task
            except asyncio.CancelledError:
                pass
        if socket is not None:
            try:
                await socket.close()
            except Exception as exc:
                logger.warning("Error closing Deriv socket: %s", exc)

    async def _send(self, payload: dict[str, Any]) -> None:
        """Send one JSON request; the app id belongs in the URL, not the body.

        Deriv's public WebSocket endpoint rejects a body-level ``app_id``.
        """
        if self._socket is None:
            raise ConnectionError("Deriv socket is not connected")
        await self._socket.send(json.dumps(payload))

    def _reset_state(self) -> None:
        """Clear subscriptions and wake request waiters instead of leaving them hung."""
        error = ConnectionError("Deriv socket disconnected")
        for future in self._pending.values():
            if not future.done():
                future.set_exception(error)
        self._pending.clear()
        self._subscriptions.clear()
        self._subscribers.clear()

    def _mark_disconnected(self) -> None:
        """Forget state after an unexpected upstream close so the next subscribe reconnects."""
        self._socket = None
        self._reset_state()

    async def _listen(self) -> None:
        """Read upstream messages until cancelled or the socket dies."""
        try:
            while self._socket is not None:
                socket = self._socket
                raw = await socket.recv()
                if not isinstance(raw, str):
                    logger.warning("Ignoring non-text Deriv message")
                    continue
                try:
                    payload: Any = json.loads(raw)
                except json.JSONDecodeError:
                    logger.warning("Ignoring malformed Deriv message")
                    continue
                if isinstance(payload, dict):
                    await self._dispatch(payload)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Deriv socket read failed: %s", exc)
            self._mark_disconnected()

    async def _dispatch(self, payload: dict[str, Any]) -> None:
        """Route a request reply, a tick or a logged stream error."""
        req_id = payload.get("req_id")
        if isinstance(req_id, int) and req_id in self._pending:
            future = self._pending.pop(req_id)
            if not future.done():
                future.set_result(payload)
        msg_type = payload.get("msg_type")
        if msg_type == "tick":
            await self._handle_tick(payload)
        elif msg_type == "error":
            logger.warning("Deriv stream error: %s", error_detail(payload))

    async def _handle_tick(self, payload: dict[str, Any]) -> None:
        """Map a Deriv tick into a GloryPicks price message and notify subscribers."""
        tick = payload.get("tick")
        if not isinstance(tick, dict):
            logger.warning("Ignoring Deriv tick message without a tick payload")
            return
        deriv_symbol = tick.get("symbol")
        # Prefer the symbol form this client actually subscribed with, so
        # aliases such as EUR/USD keep working; fall back to the canonical map.
        gp_symbol = next(
            (
                subscribed
                for subscribed in self._subscribers
                if deriv_symbol and deriv_symbols.map_symbol(subscribed) == deriv_symbol
            ),
            None,
        )
        if gp_symbol is None and deriv_symbol:
            gp_symbol = reverse_map_symbol(str(deriv_symbol))
        if gp_symbol is None:
            logger.warning("Ignoring unmapped Deriv tick symbol: %s", deriv_symbol)
            return
        try:
            price = float(tick["quote"])
            epoch = float(tick["epoch"])
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Ignoring malformed Deriv tick: %s", exc)
            return
        if not math.isfinite(price) or not math.isfinite(epoch):
            logger.warning("Ignoring malformed Deriv tick: non-finite value")
            return
        message: dict[str, Any] = {
            "type": "price",
            "symbol": gp_symbol,
            "price": price,
            "ts": int(epoch * 1000),
            "source": source_for_symbol(gp_symbol),
        }
        for callback in list(self._subscribers.get(gp_symbol, ())):
            try:
                await callback(message)
            except Exception as exc:
                logger.warning("Deriv price callback failed: %s", exc)


# Match the name used by the other provider WebSocket modules.
DerivWebSocket = DerivWebSocketClient


class DerivWebSocketManager:
    """Own the process-wide multiplexed Deriv client."""

    def __init__(self, socket_factory: SocketFactory | None = None) -> None:
        """Create a manager; the connection is lazy."""
        self.socket_factory = socket_factory
        self._client: DerivWebSocketClient | None = None

    @property
    def client(self) -> DerivWebSocketClient | None:
        """Return the current shared client, if one exists."""
        return self._client

    async def get_client(self, symbol: str, callback: PriceCallback) -> DerivWebSocketClient | None:
        """Return the shared client after registering one subscriber."""
        if self._client is None or not self._client.connected:
            self._client = DerivWebSocketClient(socket_factory=self.socket_factory)
        client = self._client
        if await client.subscribe(symbol, callback):
            return client
        if not client.subscription_ids:
            await client.close()
            if self._client is client:
                self._client = None
        return None

    async def unsubscribe_symbol(self, symbol: str) -> None:
        """Drop one subscriber for a symbol, leaving the socket if still used."""
        if self._client is not None:
            await self._client.unsubscribe(symbol)

    async def close_client(self, symbol: str) -> None:
        """Compatibility alias for the other provider managers."""
        await self.unsubscribe_symbol(symbol)

    async def close_all(self) -> None:
        """Close the shared socket regardless of outstanding subscriptions."""
        if self._client is not None:
            await self._client.close()
            self._client = None


# Global manager instance, mirroring the Binance and Finnhub modules.
deriv_ws_manager = DerivWebSocketManager()
