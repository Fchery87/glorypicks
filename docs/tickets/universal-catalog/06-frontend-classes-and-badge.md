# 06: Show all classes and the listing-only badge

Spec: `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md` — story 4, test seam 3
Blocked by: 01, 04
Size: medium

## Goal

Make the new catalog usable in the UI: every asset class is filterable and listing-only symbols are visibly marked without changing watchlist or journal behaviour.

## Done when

- [x] `TickerSearch` and `SymbolPicker` use the shared `AssetClass` values and offer filters for all nine classes, replacing their local filter types and hardcoded button lists.
- [x] `mapSymbolSearchResponse` preserves `has_live_data`, and results show a visible "Listing only — no live data" badge for false values using existing design tokens and `cn()`.
- [x] Selecting a listing-only symbol keeps the current `setSymbol`/recent behaviour and shows the badge on the selected symbol.
- [x] Exact-equality fixtures in `frontend/lib/__tests__/symbolApi.test.ts` are updated for the new field; the full frontend check suite passes.

## Notes

Files likely touched: `frontend/components/TickerSearch.tsx`, `frontend/components/SymbolPicker.tsx`, `frontend/lib/symbolApi.ts`, `frontend/lib/__tests__/symbolApi.test.ts`. No new UI kit, no arbitrary Tailwind values, no watchlist/journal changes.
