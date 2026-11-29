# Spec: universal ticker catalog

Status: draft (test seams agreed with owner 2026-11-29)
Related: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md`, `docs/decisions/0001-deriv-opt-in-provider.md`

## Problem

GloryPicks can only discover a curated catalog of 14 symbols: eight stocks/ETFs, three crypto and three forex pairs. The owner wants to browse and search tickers across stocks, indices, forex, commodities, cryptocurrencies, bonds, fixed income, ETFs and derivatives. No current provider covers all of these, and real-time data for every listed ticker would require paid licensed feeds. The catalog also gives no indication of whether a symbol can actually produce live data.

## Goal

Make the symbol catalog searchable across all nine requested asset classes, sourced from the free provider lists GloryPicks already has plus a committed snapshot, with live data and signals fetched only for symbols the owner selects. Listing-only symbols are visible and selectable but clearly marked as having no live data.

## User stories and acceptance criteria

### 1. As the owner, I want to browse and search every ticker class, so I can find any instrument from one place.

- Given the merged catalog, when `GET /symbols/search?q=app` is called, then matching symbols are returned, deduplicated by symbol, ordered by asset class then symbol, and capped by `limit`.
- Given `asset_class=bond` (or `fixed_income`, `commodity`, `etf`, `derivative`, `stock`, `crypto`, `forex`, `index`), when searching, then only symbols of that class are returned.
- Given the same symbol appears in several sources, when the catalog is merged, then exactly one entry exists and the provider with the highest precedence wins; the precedence is fixed as `finnhub`, `alphavantage`, `binance`, `deriv`, `snapshot`, and duplicates within one provider keep their first occurrence.
- Given every provider fetch fails, when the catalog refreshes, then snapshot entries are still returned and the endpoint neither fails nor returns an empty list.
- Given no query, when `GET /symbols/search` is called, then the existing trending/recent behaviour is unchanged except for the new classes and availability field. `trending` keeps today's hand-curated insertion order from `symbol_service._default_catalog`, not provider merge order; `recent` keeps session-history order. Neither gains an `asset_class` filter.

### 2. As the owner, I want live availability shown honestly, so I never expect a chart from a listing-only ticker.

- `SymbolMetadata` carries `has_live_data: bool`, defaulting to **false**. It is computed at request time as true only when the entry came from a configured live provider, or when the symbol is a `kind="real"` entry in `deriv_symbols.SYMBOL_MAP` and `DERIV_ENABLED` is on with a non-empty `DERIV_APP_ID`. `DEMO_MODE` never makes it true, and `kind="synthetic"` entries never count as live.
- Given a bond, fixed-income, commodity or derivative snapshot entry, when searching, then `has_live_data` is false.
- Given a Deriv synthetic index, when searching, then `has_live_data` is false because no real provider serves it outside demo mode.
- Given `DERIV_ENABLED` changes, when the next search runs, then `has_live_data` reflects the new setting without a catalog refresh.
- Given a listing-only symbol, when `GET /data?symbol=...` is called with demo mode off, then the existing 503 `provider_unavailable` response is returned and no synthetic fallback occurs. This is the honest error path; no new chart seam is required.
- Given an older API response without `has_live_data`, when the frontend maps it, then the symbol is not mislabelled as listing-only.

### 3. As the owner, I want the catalog kept current without breaking offline use, so search works even when a provider is down.

- Given an injected clock and injected fetchers, when the clock is inside `SYMBOL_CATALOG_TTL_SECONDS`, then no provider fetch occurs and the cached catalog is used; after the TTL, a refresh occurs.
- Given a fetcher times out, is rate-limited, or returns malformed data, when refresh runs, then that provider's batch is skipped (or only its malformed entries are dropped), the error is logged, and all remaining entries plus the snapshot are still served.
- Given the committed snapshot is missing or invalid JSON at startup, when `SymbolService` is constructed, then the error is logged and the service still starts with provider entries only; symbol endpoints do not fail.
- Given a symbol stored in session history is absent from a refreshed catalog, when `GET /symbols/recent` is called, then that symbol is dropped from the response rather than causing a 500.
- Tests inject fetchers and the clock; no live provider endpoint is contacted by tests.

### 4. As the owner, I want the UI to expose the new classes and badges, so the catalog is actually usable.

- Frontend `AssetClass` includes all nine values. `TickerSearch` and `SymbolPicker` replace their local filter types and hardcoded filter buttons so all nine classes are selectable.
- `mapSymbolSearchResponse` preserves `has_live_data`, defaulting to `true` for older responses, and the results list shows a visible "Listing only — no live data" badge for false values using existing design tokens and the `cn()` helper.
- Selecting a listing-only symbol keeps the current `setSymbol`/recent behaviour and shows the badge on the selected symbol; no watchlist or journal changes are part of this feature.

### 5. As the owner, I want no new paid dependency, so this stays free for personal use.

- The catalog uses only provider symbol endpoints already available to GloryPicks plus a committed JSON snapshot for classes no free provider lists.
- Catalog crypto symbols `BTCUSD`, `ETHUSD` and `SOLUSD` are recognised by the Binance routing check so their live availability is real, not assumed.
- Given `DEMO_MODE` off and Binance available, when `provider_chain("BTCUSD")` runs, then the Binance adapter is selected and `GET /data` reports `source: "binance"`; existing source assertions in `test_market_data.py` and `test_deriv_provider_chain.py` are updated for the new symbols.
- No dependency, CI or workflow changes. No credential or secret is committed. Bonds, fixed income and derivatives are listing-only until a live provider is added.

## Test seams

Agreed with the owner:

1. `GET /symbols/search` — class filters, deduplication, availability badge, TTL-independent responses and snapshot fallback; and `/symbols/recent` — stale-symbol resilience. Existing tests in `backend/tests/test_symbols.py` are the pattern; their exact-equality assertions must be updated for the new field.
2. `SymbolService` with injected fetchers and clock — merge precedence, per-provider failure handling, snapshot validation and capability computation. Entirely offline.
3. Frontend `frontend/lib/symbolApi.ts` mapping plus `frontend/components/TickerSearch.tsx` and `frontend/components/SymbolPicker.tsx` — badge rendering and filter coverage. Existing tests in `frontend/lib/__tests__/symbolApi.test.ts` are the pattern; their exact-equality fixtures must be updated for the new field.
4. `fetch_candles()` and `GET /data` — Binance routing and provenance for catalog crypto symbols. Existing tests in `backend/tests/test_market_data.py` are the pattern.

## Decisions that constrain the build

- **Asset classes:** extend `AssetClass` in backend and frontend with `commodity`, `bond`, `fixed_income`, `etf` and `derivative`, keeping all four existing values and their string values.
- **Contract:** `SymbolMetadata` gains `has_live_data: bool = False`; `sector` and `exchange` gain empty-string defaults so snapshot entries need only `symbol`, `name` and `asset_class`. The frontend mapper defaults a missing field to `true` for backwards compatibility with older servers.
- **Capability:** stored per entry as internal provenance (`finnhub`/`alphavantage`/`binance`/`deriv`/`snapshot`), but `has_live_data` is computed at request time from provenance plus current settings and the Deriv symbol map. It is never cached with the catalog, so flag or key changes take effect immediately.
- **Sources:** Finnhub (stocks/ETFs, forex, crypto), Alpha Vantage listing status (US stocks/ETFs), Binance exchange info (crypto), Deriv `active_symbols` (forex, crypto, synthetic indices). Bonds, fixed income, commodities and derivatives come from a committed JSON snapshot until a free live source is available.
- **Merge:** deduplicate by normalised symbol using the fixed precedence above; sort search results by asset class then symbol; keep `trending` insertion order and `recent` session order. No symbol name is invented beyond what a source supplies.
- **Refresh:** `SYMBOL_CATALOG_TTL_SECONDS` (default 3600) with an in-memory cache and a committed snapshot as the floor. Fetchers and clock are injected so tests never use the network or sleep.
- **Scope:** catalog and display only, with one explicit exception: adding catalog crypto forms to the Binance routing check. No change to signal generation, Trade Plan gating or tier rules.

## Out of scope

- Live prices, charts or signals for every catalog symbol; live data remains on-demand for selected symbols.
- Paid data providers, exchange-licensed real-time feeds, and exhaustive global bond/fixed-income coverage.
- Making listing-only symbols produce demo or synthetic data.
- Watchlist and journal persistence of the availability badge, auth, tiers, migrations, CI/workflow changes, and dependency additions.

## Open questions

- Which authoritative free list should seed bonds and fixed income in the snapshot? — **owner**; until answered, the snapshot contains a small illustrative set, clearly listing-only.
- Should Deriv synthetic indices be classified as `derivative` or remain `index`? — **owner**; default is to keep their current classification.
