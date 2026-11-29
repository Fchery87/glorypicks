# Spec: Deriv market-data adapter

Status: draft
Related: `docs/research/deriv-websocket-data-provider.md`, `docs/superpowers/specs/2026-10-04-enterprise-readiness-design.md` (decisions D1–D11)

Agreed during drafting:
- Test seams (owner, 2026-11-28): `fetch_candles()`/`GET /data`, `DerivAdapter` with a fake socket, and `setup_provider_stream()`/`ws` with a fake client. No frontend seam.
- Synthetic boundary (owner, 2026-11-28): Deriv synthetic indices are only reachable when `DEMO_MODE` is on. They are never shown as real market data, and the existing deterministic `DemoAdapter` remains the default demo feed.

## Problem

GloryPicks' live feeds are Finnhub for stocks/forex and Binance for crypto. Finnhub's free tier is rate-limited for streaming, and neither provider offers a 24/7 synthetic market for practising price action outside market hours. The existing `DemoAdapter` covers synthetic candles, but deterministically and without a live feed. Deriv's WebSocket API offers live ticks and OHLC candles for forex, indices, crypto and synthetic indices at no data charge, with no authentication required for market data.

The risk is licence, not price: Deriv's API terms permit personal use but prohibit storing feed data beyond a 24-hour cache, disclaim accuracy, and allow termination without notice. The integration must be opt-in, clearly labelled, and must not become the sole source of anything the owner cares about.

## Goal

Add Deriv as an opt-in provider for historical candles and live price ticks, with honest source labels, so the owner can use Deriv's real-market instruments in the existing dashboard without changing default behaviour or weakening existing provider guarantees.

## User stories and acceptance criteria

### 1. As the owner, I want Deriv opt-in and never the default, so existing behaviour is unchanged until I choose it.

- Given `DERIV_ENABLED` is false and `DEMO_MODE` is false, when `provider_chain(symbol)` is called, then the chain is exactly one of today's three shapes: `DemoAdapter` only in demo mode, Binance only for crypto, or Finnhub plus Alpha Vantage for other symbols according to configured keys. No Deriv adapter appears.
- Given `DEMO_MODE` is true and `DERIV_ENABLED` is false, when `provider_chain(symbol)` is called for any symbol, then the chain is `DemoAdapter` only.
- Given `DEMO_MODE` is false, `DERIV_ENABLED` is true, `DERIV_APP_ID` is set, and the symbol is in the explicit symbol map, when `provider_chain(symbol)` is called, then a Deriv adapter is appended after the existing providers for that symbol: after Binance for crypto, after Finnhub/Alpha Vantage for other symbols.
- Given `DERIV_ENABLED` is true but `DERIV_APP_ID` is empty, when settings load and `provider_chain` runs, then no Deriv adapter appears and no error is raised at import time.
- Given a symbol absent from the explicit symbol map, when `provider_chain` runs, then no Deriv adapter appears and no Deriv request is sent.
- Given Deriv candles of a symbol are in the cache and `DERIV_ENABLED` is then set to false, when `fetch_candles()` or signal computation runs, then the cached entry carrying source `deriv` or `deriv_synthetic` is not served; configured providers are used instead, or the existing 503 path fires.
- Given a signal response was cached while `DERIV_ENABLED` was true, when the flag is turned off and the signal is recomputed, then `data_sources` no longer reports `deriv` or `deriv_synthetic`.

### 2. As the owner, I want real historical candles from Deriv, so signals and the ICT Map compute from OHLC the engine already understands.

- Given `Interval.M15` and `limit=50`, when `DerivAdapter.get_historical_data()` runs against a fake socket, then the request contains `ticks_history: <mapped symbol>`, `style: "candles"`, `granularity: 900`, `count: 50`, `end: "latest"`, `subscribe` absent or 0, and the configured `app_id`.
- Given a fake response whose `candles` array is deliberately out of order with fields `{epoch, open, high, low, close}`, when the response is mapped, then the result is `Candle` objects ordered oldest to newest, with `t` from `epoch`, `o/h/l/c` from the matching fields, and `v == 0.0` because Deriv candles carry no volume.
- Given `Interval.W1` or `Interval.MO1`, when the adapter is asked for candles, then it returns no candles rather than substituting Deriv's largest granularity of 86400 seconds; the chain falls through to the next provider.
- Given an error response, an unmapped symbol, an empty `candles` array, or a socket failure, when the adapter runs, then it returns no candles or raises, `fetch_candles()` proceeds to the next provider, and `ProviderUnavailableError` is raised only if none remain.
- Given Deriv-sourced candles with `v == 0.0`, when a signal is computed, then volume-dependent strength bonuses and low-volume risk penalties are not asserted from a zero value; the signal explanation claims no volume confirmation.

### 3. As the owner, I want source labels that distinguish real from synthetic, so generated candles are never presented as real market data.

- Given a Deriv real-market symbol, when `GET /data?symbol=...&interval=15m` returns, then `body["source"] == "deriv"`.
- Given `DEMO_MODE` is true, `DERIV_ENABLED` is true, and the symbol is explicitly mapped as a Deriv synthetic index, when `GET /data` returns, then `body["source"] == "deriv_synthetic"` and the candles have the same shape as real candles.
- Given `DEMO_MODE` is true and a symbol is not mapped as synthetic, when `GET /data` returns, then the source remains `demo` from the deterministic `DemoAdapter`.
- Given a Deriv fetch was cached, when the cached value is returned, then the same source value is preserved, not replaced by a generic or demo label.
- Given `GET /signal?symbol=...` for a Deriv-sourced symbol, when the response is built, then each `data_sources` value is `deriv` or `deriv_synthetic` as appropriate.

### 4. As the owner, I want live Deriv price ticks in `/ws`, so the dashboard updates in real time without a new frontend.

- Given a symbol marked in the map as Deriv-only or `prefer_deriv`, when `setup_provider_stream(symbol, ...)` runs, then it returns a Deriv stream client and the endpoint does not start fallback polling for that symbol.
- Given a shared symbol that is not marked `prefer_deriv`, when `setup_provider_stream` runs, then the existing Binance-for-crypto and Finnhub-for-other selection is unchanged.
- Given the Deriv stream emits `{msg_type: "tick", tick: {epoch, quote, symbol}}`, when the callback runs, then the broadcast message has `type: "price"`, `price: quote`, `ts: epoch * 1000`, a `source` of `deriv` or `deriv_synthetic`, and a symbol already translated into GloryPicks' form.
- Given the Deriv socket fails to connect, is rejected, or a subscription request is rejected, when `setup_provider_stream` runs, then it returns `None` and the existing fallback polling path starts for that symbol.
- Given a mid-stream `{msg_type: "error"}` message, when the callback runs, then the error is logged and the connection remains usable for later valid ticks.
- Given two clients subscribe to the same Deriv symbol and one disconnects, when cleanup runs, then the shared subscription stays and the socket is not closed; only when the last subscriber for that symbol disconnects is `forget` sent, and the socket closes only when no subscriptions remain.
- Given the Deriv socket closes unexpectedly, when the next subscribe for that symbol arrives, then a fresh connection and subscription are established rather than reusing the dead client.

### 5. As the owner, I want bounded, safe resource use, so a free revocable feed cannot break the app.

- Given one process with several Deriv subscriptions, when requests are sent, then one shared WebSocket is used, each request carries a unique `req_id`, and each accepted subscription records its subscription ID for `forget`. This is observable on the fake socket used at the adapter seam.
- Given no provider returns candles and `DEMO_MODE` is false, when `GET /data` is called, then the existing 503 response with `code: "provider_unavailable"` is returned; Deriv never silently triggers demo fallback.
- Given `DerivAdapter.check_health()` is called against a fake socket that replies to `ping`, then it returns `(True, None)`; given a socket failure or an error reply, then it returns `(False, <message>)`.
- Given Deriv terms are terminated mid-session and the stream starts failing, when `/ws` runs, then the existing fallback path keeps the dashboard alive with a logged warning.

## Test seams

Agreed with the owner:

1. `fetch_candles()` and `GET /data` — history, source labels, cache invalidation and the 503 path. Existing tests in `backend/tests/test_market_data.py` are the pattern.
2. `DerivAdapter.get_historical_data()` and `check_health()` with a fake/injected socket — request shape, candle mapping, health, and connection bookkeeping, entirely offline.
3. `setup_provider_stream()` and the `/ws` endpoint with a fake Deriv client — provider selection, message mapping, cleanup and fallback. Existing tests in `backend/tests/test_websocket.py` are the pattern.

No frontend seam. No live Deriv endpoint is contacted by tests.

## Decisions that constrain the build

- **Opt-in config:** add `DERIV_ENABLED: bool = False`, `DERIV_APP_ID: str = ""`, and `DERIV_WS_URL` defaulting to the current legacy endpoint. No new dependency: `websockets` is already used by `backend/app/adapters/binance_ws.py`. The endpoint default is provisional and may be changed without changing behaviour.
- **Precedence:** `DEMO_MODE` wins. Deriv is appended after existing providers in the history chain, never inserted before them, and never auto-enabled. Inside `DEMO_MODE`, only explicitly mapped synthetic symbols may use Deriv; every other symbol stays on the deterministic `DemoAdapter`.
- **Streaming selection:** provider choice for `/ws` is driven by the symbol map's flags (`prefer_deriv` or Deriv-only), not by reordering the history chain. Shared symbols keep their current Binance/Finnhub route.
- **Source labels:** extend `DataSource` in `backend/app/models/__init__.py` with `"deriv"` and `"deriv_synthetic"`. Synthetic vs real is decided by the explicit symbol map, never by parsing arbitrary symbol strings. Backend labels are in scope; frontend rendering of the two new labels is a follow-up (see Out of scope).
- **Symbol map:** an explicit, code-level map of GloryPicks symbols to Deriv symbols, with a classification of `real`, `synthetic` and `prefer_deriv`, discoverable via `active_symbols`. Unknown symbols fail closed. No dynamic name guessing.
- **Candle shape:** Deriv's `candles` response has no volume field; `Candle.v` is `0.0`. Granularity is a direct lookup from `Interval` to Deriv's allowed values; `W1` and `MO1` have no Deriv equivalent and fail closed. Volume-dependent engine checks must treat zero volume as unavailable, not as evidence.
- **Connection model:** one multiplexed WebSocket per process, `req_id` per request, subscription IDs tracked, `forget` on the last unsubscribe for a symbol, close when no subscriptions remain. Invalid messages are logged and skipped; reconnect happens on the next subscribe. A single uvicorn worker is assumed; multi-worker coordination is out of scope.
- **Cache invalidation:** cached `CandleFetch` values carry their source, and `fetch_candles()` plus signal computation must reject Deriv-sourced cached values once Deriv is disabled.
- **Retention:** no new long-lived persistence of Deriv candles. The existing cache TTL is 300 seconds (`config.py`, `utils/cache.py`), well inside Deriv's 24-hour cache allowance. Existing signal persistence and journal behaviour are unchanged.
- **Health:** `check_health()` is implemented on the adapter only. Adding Deriv to the health router is out of scope.

## Out of scope

- Any frontend change, including rendering labels for the two new sources. Until that follow-up, the dashboard may show an unrecognised source label for Deriv data.
- Deriv trading/execution endpoints (`buy`, `sell`, `proposal`), OAuth, accounts, balances and markups.
- Live `ohlc` candle pushes. Signals already recompute from history on a 60-second cycle.
- Deriv support for `W1`/`MO1`, deep backtesting history storage, or long-term candle persistence.
- Changing the default provider, removing Finnhub/Binance/Alpha Vantage, or changing the deterministic `DemoAdapter` behaviour for non-Deriv symbols.
- Multi-worker coordination, CI or workflow changes, and dependency additions.
- Any public/commercial exposure of the integration, or use from a restricted jurisdiction.

## Open questions

- Which WebSocket endpoint receives long-term candle/symbol support as Deriv migrates from legacy to the Options API? — **owner, with Deriv support**. Blocks enabling the flag, not building the adapter.
- Do all symbols in the owner's watchlist have Deriv equivalents with adequate history depth? — **owner**, verified against `active_symbols`.
- Does clause 2.1's "derived content" reach computed signals and journal entries? — **owner**; low practical risk for private use, not answered by the terms.
- Should the frontend learn to render `deriv` and `deriv_synthetic` labels? — **owner**; a small follow-up spec, deliberately excluded here.
