# 01: Add Deriv config, source labels and symbol map

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — stories 1–5, decisions "Opt-in config", "Source labels", "Symbol map"
Blocked by: none
Size: small

## Goal

Establish the stable interfaces every later Deriv ticket builds against: opt-in settings, two honest source labels, and an explicit symbol map that fails closed. This is the prefactor that keeps the remaining slices thin.

## Done when

- [ ] `Settings` has `DERIV_ENABLED: bool = False`, `DERIV_APP_ID: str = ""`, and `DERIV_WS_URL` defaulting to the current legacy endpoint; loading settings with an empty app id raises no error.
- [ ] `DataSource` includes `"deriv"` and `"deriv_synthetic"`; backend typecheck passes. Frontend types are deliberately untouched.
- [ ] A symbol-map module exposes a classifier returning `real`, `synthetic`, `prefer_deriv` or `None`, and a mapper from GloryPicks symbol to Deriv symbol; unknown symbols return `None` and no name is guessed.
- [ ] Tests cover each item above and the full check suite passes.

## Notes

Files likely touched: `backend/app/config.py`, `backend/app/models/__init__.py`, new `backend/app/adapters/deriv_symbols.py`. Test seam: settings import and direct map calls, no network. Keep `DEMO_MODE` precedence unchanged.
