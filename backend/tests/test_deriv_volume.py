"""Volume-less candles must not manufacture volume confirmations or penalties.

Deriv maps its OHLC candles to ``v == 0.0``. The guard under test is
source-agnostic: an all-zero volume series means volume data is unavailable,
regardless of which provider produced it.
"""

import asyncio
from typing import Any

import pytest

from app.engine import SignalEngine
from app.engine.ai_enhancer import SignalQualityScorer
from app.engine.ict_phase1_enhancements import ICTPhase1Enhancements
from app.models import Candle, CandleFetch
from app.routers import signal as signal_router

_POOL = {"buy_side": {"pool": 100.0}, "sell_side": {}}


def _candles(count: int, volume: float) -> list[Candle]:
    """Flat OHLC candles with a caller-supplied volume."""
    return [
        Candle(
            t=1_700_000_000 + i * 900,
            o=100.0,
            h=100.05,
            l=99.95,
            c=100.0,
            v=volume,
        )
        for i in range(count)
    ]


def _sweep_candles(volumes: list[float]) -> list[Candle]:
    """Ten quiet candles followed by a bearish poke above a pool at 100."""
    assert len(volumes) == 10
    candles: list[Candle] = []
    for i, volume in enumerate(volumes):
        if i == len(volumes) - 1:
            candles.append(
                Candle(t=1_700_000_000 + i * 900, o=101.0, h=101.2, l=99.95, c=100.0, v=volume)
            )
        else:
            candles.append(
                Candle(t=1_700_000_000 + i * 900, o=100.0, h=100.05, l=99.95, c=100.0, v=volume)
            )
    return candles


def _ai_candles(volumes: list[float]) -> list[Candle]:
    """Twenty gently rising candles with a constant range (no other risk factor)."""
    return [
        Candle(
            t=1_700_000_000 + i * 900,
            o=100.0 + i * 0.01,
            h=100.05 + i * 0.01,
            l=99.95 + i * 0.01,
            c=100.0 + i * 0.01,
            v=volume,
        )
        for i, volume in enumerate(volumes)
    ]


def test_zero_volume_skips_liquidity_sweep_volume_bonus() -> None:
    """All-zero volume must not add the ``+20`` above-average-volume bonus."""
    sweeps = ICTPhase1Enhancements().detect_liquidity_sweeps(_sweep_candles([0.0] * 10), _POOL)
    assert len(sweeps) == 1
    assert sweeps[0].strength == 75.0


def test_genuine_volume_keeps_liquidity_sweep_volume_bonus() -> None:
    """With real volume the existing above-average bonus is unchanged."""
    sweeps = ICTPhase1Enhancements().detect_liquidity_sweeps(
        _sweep_candles([100.0] * 9 + [200.0]), _POOL
    )
    assert len(sweeps) == 1
    assert sweeps[0].strength == 95.0


def test_zero_volume_phase1_rationale_claims_no_volume_confirmation() -> None:
    """A signal explanation must say explicitly that volume cannot confirm."""
    _bonus, rationale = ICTPhase1Enhancements().calculate_phase1_enhancement(
        candles=_candles(50, 0.0),
        liquidity_pools={"buy_side": {}, "sell_side": {}},
        base_strength=50.0,
        recommendation="neutral",
    )
    assert any("no volume confirmation" in line.lower() for line in rationale)


def test_genuine_volume_phase1_rationale_is_unchanged() -> None:
    """Candles with real volume produce no 'unavailable' note."""
    _bonus, rationale = ICTPhase1Enhancements().calculate_phase1_enhancement(
        candles=_candles(50, 100.0),
        liquidity_pools={"buy_side": {}, "sell_side": {}},
        base_strength=50.0,
        recommendation="neutral",
    )
    assert not any("volume confirmation" in line.lower() for line in rationale)


def test_zero_volume_skips_low_volume_risk_penalty() -> None:
    """All-zero volume must not trigger the ``+20`` low-volume risk penalty."""
    score = SignalQualityScorer().enhance_signal(
        candles=_ai_candles([0.0] * 20),
        pattern_type="neutral",
        base_strength=50.0,
        base_confidence=50.0,
    )
    assert score.false_signal_risk == 0.0


def test_genuine_low_volume_risk_penalty_is_unchanged() -> None:
    """A real volume drop still triggers the low-volume risk penalty."""
    score = SignalQualityScorer().enhance_signal(
        candles=_ai_candles([100.0] * 15 + [10.0] * 5),
        pattern_type="neutral",
        base_strength=50.0,
        base_confidence=50.0,
    )
    assert score.false_signal_risk == 20.0


def test_deriv_sourced_signal_claims_no_volume_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A signal built from Deriv-sourced zero-volume candles says so."""
    candles = _candles(200, 0.0)

    async def fake_fetch(symbol: str, interval: Any, limit: int, cache: Any = None) -> CandleFetch:
        return CandleFetch(candles=candles, source="deriv")

    monkeypatch.setattr(signal_router, "_cache", None)
    monkeypatch.setattr(signal_router, "fetch_candles", fake_fetch)
    signal = asyncio.run(signal_router.compute_signal("VOL", "swing"))

    assert signal.data_sources == {"15m": "deriv", "1h": "deriv", "1d": "deriv"}
    assert any("no volume confirmation" in line.lower() for line in signal.rationale)


def test_zero_volume_guard_is_source_agnostic(monkeypatch: pytest.MonkeyPatch) -> None:
    """The guard reads volumes, not the provider label."""
    candles = _candles(200, 0.0)

    async def fake_fetch(symbol: str, interval: Any, limit: int, cache: Any = None) -> CandleFetch:
        return CandleFetch(candles=candles, source="finnhub")

    monkeypatch.setattr(signal_router, "_cache", None)
    monkeypatch.setattr(signal_router, "fetch_candles", fake_fetch)
    signal = asyncio.run(signal_router.compute_signal("VOL", "swing"))

    assert signal.data_sources == {"15m": "finnhub", "1h": "finnhub", "1d": "finnhub"}
    assert any("no volume confirmation" in line.lower() for line in signal.rationale)


def test_genuine_volume_signal_output_is_unchanged() -> None:
    """Full signals from real-volume candles carry no 'unavailable' note."""
    candles = _candles(200, 100.0)
    signal = SignalEngine().generate_signal(
        symbol="VOL",
        candles_15m=candles,
        candles_1h=candles,
        candles_1d=candles,
    )
    assert not any("volume confirmation" in line.lower() for line in signal.rationale)
