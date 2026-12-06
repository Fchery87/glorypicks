"""Focused tests for symbol discovery."""

from fastapi.testclient import TestClient

from app.auth import issue_token
from app.main import app
from app.models import AssetClass
from app.models.symbol import SymbolMetadata
from app.routers import symbols as symbols_router
from app.routers.symbols import service
from app.services.symbol_service import SymbolService


def make_catalog_entry(symbol: str, asset_class: AssetClass) -> SymbolMetadata:
    return SymbolMetadata(symbol=symbol, name=symbol, asset_class=asset_class)


def test_search_and_metadata() -> None:
    response = TestClient(app).get("/symbols/search?q=apple")
    assert response.status_code == 200
    assert response.json()[0] == {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "asset_class": "stock",
        "sector": "Technology",
        "exchange": "NASDAQ",
        "has_live_data": False,
    }


def test_search_filters_asset_class_and_validates_limit() -> None:
    client = TestClient(app)
    assert (
        all(
            item["asset_class"] == "crypto"
            for item in client.get("/symbols/search?q=USD&asset_class=crypto").json()
        )
        is True
    )
    assert client.get("/symbols/search?limit=0").status_code == 422


def test_search_accepts_every_asset_class_and_orders_by_class_then_symbol() -> None:
    client = TestClient(app)
    for asset_class in AssetClass:
        response = client.get(f"/symbols/search?asset_class={asset_class.value}")
        assert response.status_code == 200
        assert all(item["asset_class"] == asset_class.value for item in response.json())

    response = client.get("/symbols/search?limit=100")
    assert response.status_code == 200
    entries = response.json()
    assert len(entries) <= 100
    assert [(item["asset_class"], item["symbol"]) for item in entries] == sorted(
        (item["asset_class"], item["symbol"]) for item in entries
    )
    assert len(client.get("/symbols/search?limit=2").json()) == 2


def test_recent_symbols_are_session_scoped_and_normalized() -> None:
    client = TestClient(app)
    assert (
        client.post("/symbols/recent/aapl", headers={"X-Session-Token": issue_token("one")}).json()[
            "symbol"
        ]
        == "AAPL"
    )
    assert (
        client.get("/symbols/recent", headers={"X-Session-Token": issue_token("two")}).json() == []
    )
    assert (
        client.get("/symbols/recent", headers={"X-Session-Token": issue_token("one")}).json()[0][
            "symbol"
        ]
        == "AAPL"
    )
    assert (
        client.post(
            "/symbols/recent/unknown", headers={"X-Session-Token": issue_token("one")}
        ).status_code
        == 404
    )


def test_recent_drops_symbols_removed_after_catalog_refresh(monkeypatch) -> None:
    replacement = SymbolService(
        fetchers={"finnhub": lambda: [make_catalog_entry("VANISH", AssetClass.STOCK)]},
        clock=lambda: 0.0,
        ttl_seconds=1,
    )
    monkeypatch.setattr(symbols_router, "service", replacement)
    client = TestClient(app)
    assert (
        client.post(
            "/symbols/recent/VANISH", headers={"X-Session-Token": issue_token("one")}
        ).status_code
        == 200
    )

    replacement._fetchers = {"finnhub": lambda: []}
    replacement._clock = lambda: 1.0
    assert (
        client.get("/symbols/recent", headers={"X-Session-Token": issue_token("one")}).json() == []
    )


def test_trending_and_routes() -> None:
    client = TestClient(app)
    response = client.get("/symbols/trending?limit=3")
    assert response.status_code == 200
    assert len(response.json()) == 3
    assert {"symbol", "name", "asset_class", "sector", "exchange"} <= response.json()[0].keys()
    assert client.get("/symbols/trending?asset_class=crypto").status_code == 200


def test_service_catalog_is_available() -> None:
    assert service.get(" msft ") is not None
