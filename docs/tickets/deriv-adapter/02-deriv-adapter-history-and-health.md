# 02: Implement DerivAdapter for historical candles and health

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 2, story 5 health criterion
Blocked by: 01
Size: medium

## Goal

Provide a `ProviderAdapter` that fetches Deriv OHLC candles over a fakeable socket and reports health, so history can be tested entirely offline.

## Done when

- [ ] For `Interval.M15`, `limit=50`, the request contains `ticks_history: <mapped symbol>`, `style: "candles"`, `granularity: 900`, `count: 50`, `end: "latest"`, `subscribe` absent or 0, and the configured `app_id`.
- [ ] Out-of-order `{epoch, open, high, low, close}` candles are mapped to `Candle` objects ordered oldest to newest with `v == 0.0`.
- [ ] `Interval.W1` and `Interval.MO1` return no candles rather than substituting granularity 86400; errors, empty responses, unmapped symbols and socket failures return no candles or raise without crashing.
- [ ] `check_health()` returns `(True, None)` on a ping reply and `(False, message)` on socket failure or an error reply.
- [ ] Tests use an injected fake socket and cover each item above; the full check suite passes.

## Notes

Files likely touched: new `backend/app/adapters/deriv.py`, `backend/app/adapters/__init__.py`. Test seam: adapter with fake socket. `websockets` is already a dependency. Do not add persistence or long-lived history storage.
