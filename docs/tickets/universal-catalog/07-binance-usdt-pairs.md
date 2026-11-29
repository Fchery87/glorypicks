# 07: Send catalog USD crypto forms as Binance USDT pairs

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 5, test seam 4 (follow-up to 05)
Blocked by: 05
Size: small

## Goal

Make the live availability promised by ticket 05 real: translate the catalog's USD-quoted crypto forms into the USDT pairs Binance actually lists before requesting klines, without changing catalog names or routing.

## Done when

- [ ] `get_historical_data("BTCUSD", ...)` requests `symbol="BTCUSDT"`, `ETHUSD` requests `ETHUSDT`, and `SOLUSD` requests `SOLUSDT` — asserted offline by replacing the adapter's `client` with a recording double and checking `params["symbol"]`; no network call is made.
- [ ] Existing forms are unchanged: `BTC/USDT` still requests `BTCUSDT`, already-USDT inputs (`BTCUSDT`, `ETHUSDT`, `SOLUSDT`) request themselves, and an unrelated symbol still follows the current slash-strip/uppercase path.
- [ ] Candles still parse from scripted kline rows, and the full backend check suite (pytest, ruff, mypy) passes with the new offline tests.

## Notes

Files likely touched: `backend/app/adapters/binance.py` (the `binance_symbol = symbol.replace("/", "").upper()` line) and a new `backend/tests/test_binance_adapter.py` that monkeypatches `client.get` to record request params and return offline kline fixtures. Keep the change to this adapter-local translation: do not rename catalog symbols, change `is_crypto()`/`provider_chain` in `market_data.py`, or touch any frontend code.
