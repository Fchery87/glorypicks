# 0001: Deriv as an opt-in provider with DEMO_MODE-gated synthetic data

Status: accepted
Date: 2026-11-28

## Context

GloryPicks needs a better live feed for a personal ICT workspace. Deriv offers free, unauthenticated WebSocket ticks and OHLC candles across forex, indices, crypto and its own generated synthetic indices. Its API terms permit personal use but prohibit storing feed data beyond a 24-hour cache, disclaim accuracy, and allow termination without notice.

`AGENTS.md` sets a hard boundary: synthetic candles are only reachable through `DEMO_MODE`, every response carries its `source`, and synthetic data must never be presented as real market data. Deriv's synthetic indices would otherwise be available with `DEMO_MODE` off, which conflicts with that boundary even if labelled honestly.

## Decision

Add Deriv as an opt-in, config-gated provider. It is appended after existing providers, never made the default, and never auto-enabled. Deriv synthetic indices are reachable only when `DEMO_MODE` is on; all other symbols in demo mode keep the deterministic `DemoAdapter`. Real-market Deriv symbols use source label `deriv`; gated synthetic symbols use `deriv_synthetic`. Frontend label rendering is deferred.

The owner chose the DEMO_MODE gate on 2026-11-28 after considering whether synthetic data could be shown as real; it cannot, because it would break the product's honesty promise and because generated candles lack the liquidity and session mechanics the analysis assumes.

## Options considered

1. **Allow labelled Deriv synthetic outside DEMO_MODE:** gives 24/7 practice data with honest labels. Cost: widens a documented `AGENTS.md` boundary and needs explicit owner approval to treat generated data as a normal feed.
2. **Keep the DEMO_MODE gate (chosen):** preserves the boundary exactly and still provides 24/7 practice candles. Cost: synthetic Deriv data is only available in demo mode, and demo mode is no longer purely deterministic for mapped synthetic symbols.
3. **Exclude synthetic indices entirely:** smallest change and no boundary question. Cost: gives up Deriv's main differentiator for off-hours practice.
4. **Show synthetic as real market data:** rejected. It would violate the honesty promise and mislead analysis even in a private tool.

## Consequences

Easier: Deriv can be trialled without changing default behaviour; existing providers and the deterministic demo feed stay intact; source labels keep generated data distinguishable.

Harder: the symbol map must classify symbols before either history or streaming selection; cached Deriv data must be invalidated when Deriv is disabled; the frontend must render both new labels; volume-dependent engine checks must treat Deriv's zero volume as unavailable.

Watch for: Deriv's revocable licence. The endpoint choice is settled for personal use — the new public endpoint is live-verified and is the default, while the legacy v3 host is unreachable from this network. Long-term commercial support should still be confirmed with Deriv support before any public exposure.

All seven implementation tickets landed on `feat/deriv-config-and-symbol-map` on 2026-11-28, the combined gate passed, and PR #5 was merged into `feat/phase-a-demo-mode` on 2026-11-29. The two new source labels are now rendered by the frontend, the first subscription-ack tick is delivered to subscribers, and PR #9 closed the live-verification follow-ups on 2026-11-29.

Open items closed on 2026-11-29:

- Watchlist coverage: five catalog symbols (`EURUSD`, `GBPUSD`, `USDJPY`, `BTCUSD`, `ETHUSD`) plus `VOL100` were confirmed against live `active_symbols` and returned live M15 candles. Stocks, US ETFs and `SOLUSD` are not offered by this Deriv API and fail closed.
- Clause 2.1 "derived content": Deriv's terms do not say whether computed signals count as prohibited stored content. The owner accepted the risk for private use and chose to keep signal persistence unchanged. Revisit before any public or commercial use.
- Endpoint longevity: the public endpoint is the documented current API and is live-verified; `DERIV_WS_URL` can override it. Accepted as a risk for personal use.
