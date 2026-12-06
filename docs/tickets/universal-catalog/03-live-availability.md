# 03: Compute live availability honestly

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 2, decision "Capability"
Blocked by: 01, 02
Size: small

## Goal

Make `has_live_data` reflect real, currently-configured provider coverage at request time, never cached with the catalog and never true for demo-only or synthetic data.

## Done when

- [x] Each catalog entry carries internal provenance (`finnhub`/`alphavantage`/`binance`/`deriv`/`snapshot`).
- [x] `has_live_data` is true only for provenance from a configured live provider, or for a `kind="real"` entry in `deriv_symbols.SYMBOL_MAP` with `DERIV_ENABLED` and a non-empty `DERIV_APP_ID`. Snapshot-only and `kind="synthetic"` entries are false.
- [x] `DEMO_MODE` never makes the flag true, and flag/key changes are reflected on the next search without a catalog refresh.
- [x] `GET /data` for a listing-only symbol keeps the 503 `provider_unavailable` response with no synthetic fallback.
- [x] Tests cover each item above; the full backend check suite passes.

## Notes

Ticket 02 stores curated entries with internal provenance `"curated"`. This records how the ticker was discovered, not whether prices are available. For example, with demo off and no stock provider configured, curated AAPL is listing-only; configuring a provider that covers AAPL changes its capability on the next search. Keyless providers such as Binance can still cover supported pairs. Test both cases without contacting a provider. Ordering and endpoint coverage belong to ticket 04; leave frontend and provider routing unchanged here.
