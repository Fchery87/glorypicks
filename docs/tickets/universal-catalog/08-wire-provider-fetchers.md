# 08: Wire real provider symbol fetchers into the catalog

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 1, decisions "Sources", "Refresh"
Blocked by: 02
Size: medium

## Goal

Make the catalog actually aggregate provider symbol lists at runtime instead of serving only the curated entries and snapshot, while keeping import and tests offline.

## Done when

- [ ] Concrete fetchers exist for Finnhub (stocks/ETFs, forex, crypto), Alpha Vantage listing status (US stocks/ETFs), Binance exchange info (crypto) and Deriv `active_symbols` (forex, crypto, synthetic), using the HTTP/WebSocket clients and API keys already in the backend.
- [ ] The `SymbolService` singleton used by `backend/app/routers/symbols.py` is constructed with those fetchers; constructing the app makes no network call, and the first catalog access triggers the TTL-gated fetch.
- [ ] A fetcher that is unconfigured (missing key) or fails is skipped and logged; the catalog still serves the remaining providers plus the snapshot and curated entries.
- [ ] Tests inject fake responses for each fetcher and assert parsed entries, provenance and failure isolation; no test contacts a provider.
- [ ] The full backend check suite passes.

## Notes

Files likely touched: `backend/app/services/symbol_fetchers.py`, `backend/app/routers/symbols.py`, and a new owned test file. Do not change the router contract, frontend, or provider routing. Keep respect for provider rate limits and never log API keys.
