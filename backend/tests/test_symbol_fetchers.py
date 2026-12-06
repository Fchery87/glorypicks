"""Ticket 08: provider-backed symbol catalog fetchers."""

from __future__ import annotations

import json
from typing import Any

from app.models import AssetClass
from app.services.symbol_fetchers import (
    fetch_alphavantage_symbols,
    fetch_binance_symbols,
    fetch_deriv_symbols,
    fetch_finnhub_symbols,
)


def test_finnhub_fetcher_parses_stock_etf_forex_and_crypto_batches() -> None:
    payloads: dict[str, list[dict[str, Any]]] = {
        "/stock/symbol": [
            {
                "symbol": "AAPL",
                "description": "Apple Inc.",
                "displaySymbol": "AAPL",
                "type": "Common Stock",
                "exchange": "US",
            },
            {
                "symbol": "SPY",
                "description": "SPDR S&P 500 ETF",
                "displaySymbol": "SPY",
                "type": "ETP",
                "exchange": "US",
            },
        ],
        "/forex/symbol": [
            {
                "symbol": "OANDA:EUR_USD",
                "description": "Euro / US Dollar",
                "displaySymbol": "EUR/USD",
            }
        ],
        "/crypto/symbol": [
            {
                "symbol": "BINANCE:BTCUSDT",
                "description": "Bitcoin",
                "displaySymbol": "BTC/USDT",
            }
        ],
    }

    def get_json(url: str, params: dict[str, str]) -> object:
        return payloads[url.removeprefix("https://finnhub.io/api/v1")]

    entries = fetch_finnhub_symbols("secret", get_json=get_json)

    assert [(entry.symbol, entry.asset_class) for entry in entries] == [
        ("AAPL", AssetClass.STOCK),
        ("SPY", AssetClass.ETF),
        ("EURUSD", AssetClass.FOREX),
        ("BTCUSD", AssetClass.CRYPTO),
    ]


def test_alphavantage_fetcher_parses_active_listing_csv() -> None:
    csv_text = (
        "symbol,name,exchange,assetType,ipo,delistingDate,status\n"
        "AAPL,Apple Inc.,NYSE,Stock,1980-12-12,,Active\n"
        "SPY,SPDR S&P 500 ETF,NYSE,ETF,1993-01-22,,Active\n"
        "OLD,Old Company,NYSE,Stock,2000-01-01,2020-01-01,Active\n"
    )

    entries = fetch_alphavantage_symbols("secret", get_text=lambda url, params: csv_text)

    assert [(entry.symbol, entry.asset_class) for entry in entries] == [
        ("AAPL", AssetClass.STOCK),
        ("SPY", AssetClass.ETF),
    ]


def test_binance_fetcher_parses_trading_usd_quoted_pairs() -> None:
    entries = fetch_binance_symbols(
        get_json=lambda url, params: {
            "symbols": [
                {
                    "symbol": "BTCUSDT",
                    "status": "TRADING",
                    "baseAsset": "BTC",
                    "quoteAsset": "USDT",
                },
                {
                    "symbol": "OLDUSDT",
                    "status": "BREAK",
                    "baseAsset": "OLD",
                    "quoteAsset": "USDT",
                },
                {
                    "symbol": "ETHBTC",
                    "status": "TRADING",
                    "baseAsset": "ETH",
                    "quoteAsset": "BTC",
                },
            ]
        }
    )

    assert [entry.symbol for entry in entries] == ["BTCUSD"]
    assert entries[0].asset_class == AssetClass.CRYPTO


def test_deriv_fetcher_parses_real_and_synthetic_markets() -> None:
    reply = {
        "active_symbols": [
            {"symbol": "frxEURUSD", "display_name": "EUR/USD", "market": "forex"},
            {"symbol": "cryBTCUSD", "display_name": "BTC/USD", "market": "cryptocurrency"},
            {"symbol": "R_100", "display_name": "Volatility 100 Index", "market": "indices"},
        ]
    }

    class FakeSocket:
        def __enter__(self) -> FakeSocket:
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

        def send(self, message: str) -> None:
            self.message = message

        def recv(self) -> str:
            return json.dumps(reply)

        def close(self) -> None:
            return None

    entries = fetch_deriv_symbols("test-app", connect=lambda url: FakeSocket())

    assert [(entry.symbol, entry.asset_class) for entry in entries] == [
        ("EURUSD", AssetClass.FOREX),
        ("BTCUSD", AssetClass.CRYPTO),
        ("VOL100", AssetClass.INDEX),
    ]
