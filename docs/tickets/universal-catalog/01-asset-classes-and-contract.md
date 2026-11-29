# 01: Extend asset classes and the symbol contract

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — decisions "Asset classes", "Contract", "Sources"
Blocked by: none
Size: small

## Goal

Establish the shared vocabulary and data contract the catalog needs: nine asset classes in backend and frontend, a symbol model that snapshot entries can construct safely, and a committed snapshot scaffold.

## Done when

- [ ] Backend `AssetClass` and frontend `AssetClass` include all nine values: the existing four plus `commodity`, `bond`, `fixed_income`, `etf`, `derivative`, with unchanged string values for the existing four.
- [ ] `SymbolMetadata` has `has_live_data: bool = False`, and `sector`/`exchange` default to empty strings; a snapshot entry can be constructed with only `symbol`, `name` and `asset_class`.
- [ ] A committed JSON snapshot file exists with at least one listing-only entry and is loadable by `SymbolService` without network access.
- [ ] Frontend `mapSymbol` defaults a missing `has_live_data` to `true` so older API responses are not mislabelled.
- [ ] Tests cover the enum values, defaults, snapshot load and mapper default; the full backend and frontend check suites pass.

## Notes

Files likely touched: `backend/app/models/__init__.py`, `backend/app/models/symbol.py`, `backend/app/data/symbol_snapshot.json`, `frontend/types/index.ts`, `frontend/lib/symbolApi.ts`, and tests. This is a deliberate wide mechanical sweep so later tickets stay thin. No dependency changes.
