# 04: Build the multiplexed Deriv live socket client

Spec: `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md` — story 4 tick mapping and error paths, story 5 connection bookkeeping
Blocked by: 01
Size: medium

## Goal

Provide a single reusable Deriv WebSocket client that maps ticks into GloryPicks messages, tracks subscriptions, and recovers cleanly, with no network in tests.

## Done when

- [ ] Several subscriptions share one socket; each request carries a unique `req_id` and each accepted subscription records its subscription ID. Observable on the fake socket.
- [ ] A `tick` message becomes a broadcast message with `type: "price"`, `price: quote`, `ts: epoch * 1000`, a `source` of `deriv` or `deriv_synthetic`, and a symbol already translated into GloryPicks' form.
- [ ] A mid-stream `error` message is logged and skipped without closing the connection; a rejected subscription surfaces as a failed connect.
- [ ] `forget` is sent only when the last subscriber for a symbol leaves; the socket closes only when no subscriptions remain; a later subscribe after a close opens a fresh connection.
- [ ] Tests use a fake socket and cover each item above; the full check suite passes.

## Notes

Files likely touched: new `backend/app/adapters/deriv_ws.py`. Test seam: adapter with fake socket. Do not change the `/ws` router in this ticket.
