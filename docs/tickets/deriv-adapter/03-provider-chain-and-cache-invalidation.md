# 03: Wire Deriv into the provider chain and cache

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 1, story 3 source labels, story 5 503 criterion
Blocked by: 01, 02
Size: medium

## Goal

Make Deriv an opt-in, appended history provider whose cached results cannot outlive the setting, while preserving today's chain shapes and 503 behaviour.

## Done when

- [ ] With `DERIV_ENABLED` false, chain shapes are exactly today's: demo only, Binance only for crypto, or Finnhub plus Alpha Vantage by key. With true, app id set and a mapped symbol, Deriv is appended after the existing providers for that symbol.
- [ ] Empty app id or an unmapped symbol adds no Deriv adapter and sends no Deriv request.
- [ ] Cached Deriv-sourced candles are not served after `DERIV_ENABLED` is set to false, and a cached signal's `data_sources` no longer reports Deriv after recomputation.
- [ ] `GET /data` reports `source: "deriv"` for Deriv real-market data, preserves that source through the cache, and still returns 503 with `code: "provider_unavailable"` when no provider has candles.
- [ ] Tests cover each item above at the `fetch_candles()` and `GET /data` seams; the full check suite passes.

## Notes

Files likely touched: `backend/app/services/market_data.py`, `backend/app/utils/cache.py`, signal source aggregation. Existing tests force `DEMO_MODE` true in `conftest.py`, so tests that exercise non-demo paths must monkeypatch it explicitly.
