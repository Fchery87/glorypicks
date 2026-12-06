# 05: Route catalog crypto symbols to Binance

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 5, test seam 4
Blocked by: 01
Size: small

## Goal

Make the live availability advertised for catalog crypto symbols real by recognising their symbol forms in the existing routing check.

## Done when

- [x] `BTCUSD`, `ETHUSD` and `SOLUSD` are recognised as crypto by `is_crypto()` / the crypto symbol set, so `provider_chain` selects Binance when `DEMO_MODE` is off.
- [x] `GET /data` for those symbols reports `source: "binance"` and existing Binance forms such as `BTC/USDT` keep working.
- [x] Existing source assertions in `backend/tests/test_market_data.py` and `backend/tests/test_deriv_provider_chain.py` are updated where the new symbols affect them; the full backend check suite passes.

## Notes

Files likely touched: `backend/app/services/market_data.py`, `backend/tests/test_market_data.py`, `backend/tests/test_deriv_provider_chain.py`. This is the one explicit scope exception in the spec; do not alter signal generation or Trade Plan gating.
