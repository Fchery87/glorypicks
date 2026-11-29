# 05: Wire Deriv live ticks into /ws

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 4 selection, fallback and cleanup
Blocked by: 01, 04
Size: medium

## Goal

Make `/ws` choose Deriv for symbols the map marks as Deriv-only or `prefer_deriv`, emit tagged price messages, and clean up shared subscriptions safely.

## Done when

- [ ] `prefer_deriv` or Deriv-only symbols return a Deriv client and start no fallback polling; shared symbols keep the existing Binance/Finnhub route unchanged.
- [ ] Broadcast price messages include `source` and a GloryPicks-form symbol.
- [ ] Connection failure or rejected subscription returns `None` and starts the existing fallback polling path.
- [ ] With two clients on one symbol, one disconnect keeps the shared subscription and socket; `forget` happens only on the last disconnect. Cleanup races do not close a socket still in use.
- [ ] Tests cover each item above at the `setup_provider_stream()` and `/ws` seams; the full check suite passes.

## Notes

Files likely touched: `backend/app/routers/websocket.py`. Existing tests in `backend/tests/test_websocket.py` stub `setup_provider_stream`; preserve that seam. Do not add live `ohlc` candle pushes.
