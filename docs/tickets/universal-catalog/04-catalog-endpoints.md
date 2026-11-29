# 04: Expose the catalog on the symbol endpoints

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 1, story 3 (`/symbols/recent`), test seam 1
Blocked by: 02, 03
Size: small

## Goal

Let clients search and filter the merged catalog through the existing endpoints without breaking current ordering or the bare-list response contract.

## Done when

- [ ] `GET /symbols/search` accepts every `asset_class` value, returns deduplicated symbols ordered by class then symbol, honours `limit`, and exposes `has_live_data`.
- [ ] `GET /symbols/trending` keeps today's hand-curated insertion order and `/symbols/recent` keeps session-history order; neither gains an `asset_class` filter.
- [ ] A session-history symbol missing from a refreshed catalog is dropped from `/symbols/recent` instead of causing a 500.
- [ ] Existing exact-equality assertions in `backend/tests/test_symbols.py` are updated for the new field; all endpoint tests pass.

## Notes

Files likely touched: `backend/app/routers/symbols.py`, `backend/tests/test_symbols.py`. The response remains a bare `list[SymbolMetadata]`; do not add an envelope.
