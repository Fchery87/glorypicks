"""Ticket 01: opt-in settings, honest source labels and the explicit Deriv symbol map."""

from typing import Any

import pytest

from app import config
from app.adapters import deriv_symbols
from app.models import Candle, CandleFetch


def _settings(**overrides: Any) -> config.Settings:
    return config.Settings(_env_file=None, **overrides)


def test_deriv_is_opt_in_with_a_public_endpoint_default() -> None:
    settings = _settings()
    assert settings.DERIV_ENABLED is False
    assert settings.DERIV_APP_ID == ""
    assert settings.DERIV_WS_URL == "wss://api.derivws.com/trading/v1/options/ws/public"


def test_empty_app_id_does_not_break_settings_loading() -> None:
    settings = _settings(DERIV_APP_ID="")
    assert settings.DERIV_APP_ID == ""


def test_source_labels_accept_real_and_synthetic_deriv_values() -> None:
    candle = Candle(t=0, o=1, h=1, l=1, c=1, v=0)
    assert CandleFetch(candles=[candle], source="deriv").source == "deriv"
    assert CandleFetch(candles=[candle], source="deriv_synthetic").source == "deriv_synthetic"


def test_known_real_symbol_is_mapped_to_its_deriv_identifier() -> None:
    assert deriv_symbols.map_symbol("EUR/USD") == "frxEURUSD"
    assert deriv_symbols.map_symbol("eur/usd") == "frxEURUSD"


def test_known_synthetic_symbol_is_mapped_and_classified() -> None:
    assert deriv_symbols.map_symbol("VOL100") == "R_100"
    assert deriv_symbols.classify("VOL100") == "synthetic"


def test_real_symbol_is_classified_as_real() -> None:
    assert deriv_symbols.classify("EUR/USD") == "real"


def test_unknown_symbol_is_not_guessed() -> None:
    assert deriv_symbols.map_symbol("AAPL") is None
    assert deriv_symbols.classify("AAPL") is None


def test_classifier_supports_deriv_preferred_symbols(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(deriv_symbols.SYMBOL_MAP, "EUR/USD", ("frxEURUSD", "prefer_deriv"))
    assert deriv_symbols.classify("EUR/USD") == "prefer_deriv"
