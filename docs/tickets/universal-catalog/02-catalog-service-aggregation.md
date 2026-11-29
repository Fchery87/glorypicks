# 02: Aggregate catalog sources with TTL and snapshot fallback

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 1, story 3, decisions "Merge", "Refresh"
Blocked by: 01
Size: medium

## Goal

Make `SymbolService` own a merged catalog built from injected provider fetchers plus the snapshot, with deterministic precedence, deduplication, TTL refresh and graceful degradation.

## Done when

- [ ] Provider fetchers are injectable and the clock is injectable; no test contacts a provider or sleeps.
- [ ] Within the TTL no fetch occurs; after `SYMBOL_CATALOG_TTL_SECONDS` a refresh occurs.
- [ ] Entries are deduplicated by normalised symbol with precedence `finnhub`, `alphavantage`, `binance`, `deriv`, `snapshot`; duplicates inside one provider keep the first occurrence.
- [ ] A failing, timed-out or malformed fetcher batch is skipped (or its bad entries dropped), logged, and the remaining entries plus snapshot are still returned.
- [ ] A missing or invalid snapshot is logged and the service still starts with provider entries only.
- [ ] Tests cover each item above at the `SymbolService` seam; the full backend check suite passes.

## Notes

Files likely touched: `backend/app/services/symbol_service.py`, `backend/app/config.py`, new fetcher module, `backend/tests/test_symbols.py` or a new owned test file. Do not change endpoints or frontend.
