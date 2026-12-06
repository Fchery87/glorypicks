"""Provider fetchers and injectable seams for the symbol catalog.

Fetchers are plain synchronous callables so the catalog service can keep its
deterministic merge and TTL behavior. The router builds the callables without
executing them; network access begins only when the first catalog read expires
the deferred initial load.
"""

from __future__ import annotations

import csv
import io
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import httpx
from websockets.sync.client import connect as websocket_connect

from app.config import settings
from app.models import AssetClass
from app.models.symbol import SymbolMetadata

Clock = Callable[[], float]
"""Clock returning seconds; injected so tests never sleep."""

SymbolFetcher = Callable[[], Sequence[SymbolMetadata]]
"""One provider's symbol batch. Failures are raised to the service."""

CatalogFetchers = Mapping[str, SymbolFetcher]

JsonGetter = Callable[[str, dict[str, str]], object]
TextGetter = Callable[[str, dict[str, str]], str]
SocketConnector = Callable[[str], Any]

logger = logging.getLogger(__name__)

PROVIDER_FETCH_ORDER: tuple[str, ...] = (
    "finnhub",
    "alphavantage",
    "binance",
    "deriv",
)
"""Fixed precedence: the first occurrence of a normalised symbol wins."""

SNAPSHOT_SOURCE = "snapshot"
CURATED_SOURCE = "curated"


def _http_json(url: str, params: dict[str, str]) -> object:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()


def _http_text(url: str, params: dict[str, str]) -> str:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.text


def _canonical_crypto_symbol(symbol: str) -> str:
    normalized = symbol.upper().split(":")[-1].replace("/", "").replace("-", "")
    return f"{normalized[:-4]}USD" if normalized.endswith("USDT") else normalized


def _canonical_pair(symbol: str) -> str:
    return symbol.upper().split(":")[-1].replace("/", "").replace("_", "").replace("-", "")


def fetch_finnhub_symbols(
    api_key: str, *, get_json: JsonGetter = _http_json
) -> Sequence[SymbolMetadata]:
    """Fetch Finnhub stock, ETF, forex and crypto listings."""
    entries: list[SymbolMetadata] = []
    requests = (
        ("/stock/symbol", {"exchange": "US"}),
        ("/forex/symbol", {"exchange": "oanda"}),
        ("/crypto/symbol", {"exchange": "binance"}),
    )
    for path, extra_params in requests:
        payload = get_json(f"https://finnhub.io/api/v1{path}", {**extra_params, "token": api_key})
        if not isinstance(payload, list):
            continue
        for item in payload:
            if not isinstance(item, dict):
                continue
            raw_symbol = item.get("symbol")
            if not isinstance(raw_symbol, str):
                continue
            if path == "/stock/symbol":
                asset_class = (
                    AssetClass.ETF if item.get("type") in {"ETF", "ETP"} else AssetClass.STOCK
                )
                symbol = raw_symbol.upper()
            elif path == "/forex/symbol":
                asset_class = AssetClass.FOREX
                symbol = _canonical_pair(
                    str(item.get("displaySymbol") or raw_symbol).replace("OANDA:", "")
                )
            else:
                asset_class = AssetClass.CRYPTO
                symbol = _canonical_crypto_symbol(str(item.get("displaySymbol") or raw_symbol))
            name = str(item.get("description") or item.get("displaySymbol") or symbol)
            entries.append(
                SymbolMetadata(
                    symbol=symbol,
                    name=name,
                    asset_class=asset_class,
                    exchange=str(item.get("exchange") or ""),
                )
            )
    return entries


def fetch_alphavantage_symbols(
    api_key: str, *, get_text: TextGetter = _http_text
) -> Sequence[SymbolMetadata]:
    """Fetch active US stock and ETF listings from Alpha Vantage."""
    text = get_text(
        "https://www.alphavantage.co/query",
        {"function": "LISTING_STATUS", "apikey": api_key, "state": "active"},
    )
    entries: list[SymbolMetadata] = []
    for item in csv.DictReader(io.StringIO(text)):
        if item.get("status") != "Active" or item.get("delistingDate"):
            continue
        asset_type = item.get("assetType")
        if asset_type not in {"Stock", "ETF"}:
            continue
        entries.append(
            SymbolMetadata(
                symbol=item.get("symbol", ""),
                name=item.get("name", ""),
                asset_class=AssetClass.ETF if asset_type == "ETF" else AssetClass.STOCK,
                exchange=item.get("exchange", ""),
            )
        )
    return entries


def fetch_binance_symbols(*, get_json: JsonGetter = _http_json) -> Sequence[SymbolMetadata]:
    """Fetch trading Binance USDT pairs and expose them as USD catalog symbols."""
    payload = get_json("https://api.binance.com/api/v3/exchangeInfo", {})
    if not isinstance(payload, dict) or not isinstance(payload.get("symbols"), list):
        return []
    entries: list[SymbolMetadata] = []
    for item in payload["symbols"]:
        if not isinstance(item, dict):
            continue
        if item.get("status") != "TRADING" or item.get("quoteAsset") != "USDT":
            continue
        base_asset = item.get("baseAsset")
        if not isinstance(base_asset, str) or not base_asset:
            continue
        symbol = f"{base_asset.upper()}USD"
        entries.append(
            SymbolMetadata(
                symbol=symbol, name=f"{base_asset.upper()} / USD", asset_class=AssetClass.CRYPTO
            )
        )
    return entries


def _deriv_catalog_symbol(raw_symbol: str) -> tuple[str, AssetClass] | None:
    known = {
        "R_100": ("VOL100", AssetClass.INDEX),
    }
    if raw_symbol in known:
        return known[raw_symbol]
    if raw_symbol.startswith("frx"):
        return raw_symbol[3:], AssetClass.FOREX
    if raw_symbol.startswith("cry"):
        return raw_symbol[3:], AssetClass.CRYPTO
    if raw_symbol.startswith("R_"):
        return f"VOL{raw_symbol[2:]}", AssetClass.INDEX
    if raw_symbol.startswith(("1HZ", "BOOM", "CRASH", "JD", "stpRNG")):
        return raw_symbol.upper(), AssetClass.INDEX
    return None


def fetch_deriv_symbols(
    app_id: str,
    *,
    connect: SocketConnector | None = None,
    ws_url: str = "wss://api.derivws.com/trading/v1/options/ws/public",
) -> Sequence[SymbolMetadata]:
    """Fetch Deriv's active real and synthetic symbols over its public socket."""
    connector = connect or websocket_connect
    separator = "&" if "?" in ws_url else "?"
    target = f"{ws_url}{separator}app_id={app_id}" if app_id else ws_url
    with connector(target) as socket:
        socket.send(json.dumps({"active_symbols": "full", "product_type": "basic"}))
        payload = json.loads(socket.recv())
    if not isinstance(payload, dict) or not isinstance(payload.get("active_symbols"), list):
        return []
    entries: list[SymbolMetadata] = []
    for item in payload["active_symbols"]:
        if not isinstance(item, dict) or not isinstance(item.get("symbol"), str):
            continue
        mapped = _deriv_catalog_symbol(item["symbol"])
        if mapped is None:
            continue
        symbol, asset_class = mapped
        entries.append(
            SymbolMetadata(
                symbol=symbol,
                name=str(item.get("display_name") or symbol),
                asset_class=asset_class,
                exchange="Deriv",
            )
        )
    return entries


def build_provider_fetchers() -> CatalogFetchers:
    """Build lazy provider callables without performing network I/O."""
    fetchers: dict[str, SymbolFetcher] = {}
    if settings.FINNHUB_API_KEY:
        fetchers["finnhub"] = lambda: fetch_finnhub_symbols(settings.FINNHUB_API_KEY)
    if settings.ALPHAVANTAGE_API_KEY:
        fetchers["alphavantage"] = lambda: fetch_alphavantage_symbols(settings.ALPHAVANTAGE_API_KEY)
    if not settings.DEMO_MODE:
        fetchers["binance"] = fetch_binance_symbols
    if settings.DERIV_ENABLED and settings.DERIV_APP_ID:
        fetchers["deriv"] = lambda: fetch_deriv_symbols(
            settings.DERIV_APP_ID, ws_url=settings.DERIV_WS_URL
        )
    logger.debug("Configured %d symbol catalog provider fetchers", len(fetchers))
    return fetchers
