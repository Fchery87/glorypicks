# 03: Compute live availability honestly

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 2, decision "Capability"
Blocked by: 01, 02
Size: small

## Goal

Make `has_live_data` reflect real, currently-configured provider coverage at request time, never cached with the catalog and never true for demo-only or synthetic data.

## Done when

- [ ] Each catalog entry carries internal provenance (`finnhub`/`alphavantage`/`binance`/`deriv`/`snapshot`).
- [ ] `has_live_data` is true only for provenance from a configured live provider, or for a `kind="real"` entry in `deriv_symbols.SYMBOL_MAP` with `DERIV_ENABLED` and a non-empty `DERIV_APP_ID`. Snapshot-only and `kind="synthetic"` entries are false.
- [ ] `DEMO_MODE` never makes the flag true, and flag/key changes are reflected on the next search without a catalog refresh.
- [ ] `GET /data` for a listing-only symbol keeps the 503 `provider_unavailable` response with no synthetic fallback.
- [ ] Tests cover each item above; the full backend check suite passes.

## Notes

Files likely touched: `backend/app/services/symbol_service.py`, `backend/app/services/symbol_capabilities.py` (new), `backend/tests/test_symbols.py`. Do not change the frontend or provider routing. Note: ticket 02 stores curated entries with internal provenance `"curated"`; treat that value as live to preserve ticket 01's behaviour.
