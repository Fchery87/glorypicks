# 06: Gate Deriv synthetic indices behind DEMO_MODE

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 3 synthetic criteria, decision "Precedence"
Blocked by: 01, 02, 03
Size: small

## Goal

Make Deriv synthetic indices reachable only in `DEMO_MODE`, labelled honestly, without changing the deterministic demo feed for any other symbol.

## Done when

- [ ] With `DEMO_MODE` true and `DERIV_ENABLED` true, an explicitly mapped synthetic symbol returns candles with `source: "deriv_synthetic"`.
- [ ] Any non-synthetic symbol in `DEMO_MODE` still returns deterministic `DemoAdapter` data with `source: "demo"`, whether or not Deriv is enabled.
- [ ] With `DERIV_ENABLED` false, no Deriv synthetic path is reachable even in `DEMO_MODE`.
- [ ] Tests cover each item above at the `GET /data` seam; the full check suite passes.

## Notes

Files likely touched: `backend/app/services/market_data.py`. This preserves the AGENTS.md boundary that synthetic candles are only reachable through `DEMO_MODE`; do not widen it.
