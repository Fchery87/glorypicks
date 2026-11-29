# 07: Keep signals honest on zero-volume Deriv candles

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 2 volume criterion
Blocked by: 02, 03
Size: small

## Goal

Ensure volume-dependent enhancements treat Deriv's absent volume as unavailable rather than asserting a confirmation or penalty from a zero value.

## Done when

- [ ] With all volumes zero, volume-based strength bonuses and low-volume risk penalties are not applied; a signal computed from Deriv-sourced candles claims no volume confirmation.
- [ ] Signal output for the same candles without the Deriv source uses existing behaviour unchanged.
- [ ] Tests cover the zero-volume path and the unchanged path; the full check suite passes.

## Notes

Files likely touched: `backend/app/engine/ict_phase1_enhancements.py`, `backend/app/engine/ai_enhancer.py`. This is a narrow change explicitly called for by the spec; do not alter ICT detection or Trade Plan gating rules beyond the zero-volume guard.
