---
design-reference: docs/superpowers/specs/2026-12-05-personal-use-build.md
estimated-tasks: 10
execution-method: Shipwright build-ticket, verify-live, review-change
---

# GloryPicks personal-use build plan

## Overview

This plan closes the gaps between the current tested feature set and a
dependable private workspace for the owner and their partner. It finishes the
universal ticker catalog, verifies the Phase A baseline, adds local backup and
restore, and performs a final Shipwright review.

Enterprise/public-SaaS work is deliberately excluded. The earlier enterprise
documents remain historical records and are superseded by the personal-use
decision and spec.

## Execution strategy

Use Shipwright `build-ticket` for each ready item, then `verify-live` at the API,
browser or command that the users actually use. The [existing catalog tickets](../../tickets/universal-catalog/)
are the implementation checklists: 01 (contract), 02 (aggregation) and 05
(crypto routing) have code on the reviewed branch. Reconcile open worktrees
before starting 03 (availability), 04 (endpoints), 06 (UI), 07 (Binance pair
translation) or 08 (provider fetchers). Tasks below group that work; do not
create a second catalog backlog. Use the existing illustrative snapshot and
`index` classification unless the owner chooses different values; sourcing a
larger list does not block the rest of the build.

**Catalog completion evidence (`2ebba80`):** tickets 03–08 are implemented.
The final local gate before operations work passed all 11 checks, including 255
backend tests, 71 frontend tests, both audits, and the production frontend build.
The local frontend ran under Node 22 with exFAT install warnings; verify on Node
24 with a clean install in CI.

## Task list

1. Resolve the catalog contract decisions. **Complete.**
2. Wire provider catalog fetchers into runtime. **Complete.**
3. Correct catalog ordering and dynamic live-data capability. **Complete.**
4. Finish frontend asset-class filters and listing-only badges. **Complete.**
5. Add catalog regression coverage and close the catalog ticket set. **Complete.**
6. Run and record the Phase A local, live API, Docker, and CI gates. Local gate
   is complete; live API, Docker, and current-branch CI evidence remain.
7. Add a private two-session smoke check and document session use. Implementation
   and automated checks are complete; live two-browser alert delivery remains.
8. Add safe SQLite backup and restore commands. **Implementation and smoke tests
   complete.**
9. Refresh private-use setup, operations, and completion documentation. Core
   setup, sessions, backup/restore, and Compose persistence documentation are
   complete; private-network click-through remains.
10. Run final Shipwright review and handoff.

## Task details

### Task 1: Resolve catalog contract decisions

**Depends on:** none

**Files:**

- `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md`
- `docs/GLOSSARY.md`
- `docs/decisions/` if a new decision record is needed

**Steps:**

1. Decide the authoritative source or deliberately bounded contents for bond and
   fixed-income snapshot entries.
2. Decide whether Deriv synthetic indices remain `index` or use `derivative`.
3. Update the catalog spec and glossary with the chosen terms and remove the
   resolved open questions.

**Verify:** the catalog spec has no unresolved contract question that blocks
implementation, and its asset-class values match backend and frontend types.

**Done when:** catalog data semantics are explicit and testable.

### Task 2: Wire provider catalog fetchers into runtime

**Depends on:** Task 1

**Files:**

- `backend/app/services/symbol_fetchers.py`
- `backend/app/services/symbol_service.py`
- `backend/app/routers/symbols.py`
- provider adapter modules as needed
- `backend/tests/test_symbol_catalog_service.py`

**Steps:**

1. Define small provider-fetcher functions at the provider boundary. Each
   function returns validated `SymbolMetadata` entries or raises a provider error
   that the catalog service can isolate.
2. Use configured provider keys and feature flags to build the runtime fetcher
   mapping. Do not make network calls during module import.
3. Construct the router's `SymbolService` with the runtime fetchers while
   preserving injected fetchers for offline tests.
4. Keep the snapshot and curated catalog as the floor when provider fetches fail.
5. Add tests proving runtime wiring is opt-in and one provider failure does not
   discard other sources.

**Verify:** `uv run pytest tests/test_symbol_catalog_service.py tests/test_symbols.py -v`.

**Done when:** production `/symbols/search` can use configured provider lists and
still works offline from the snapshot and curated catalog.

### Task 3: Correct catalog ordering and live-data capability

**Depends on:** Task 2

**Files:**

- `backend/app/services/symbol_service.py`
- `backend/app/models/symbol.py`
- `backend/tests/test_symbol_catalog_foundation.py`
- `backend/tests/test_symbol_catalog_service.py`

**Steps:**

1. Use ticket 03 for capability and ticket 04 for the endpoint behavior below.
   In 04, sort filtered search results by asset-class value and normalized symbol
   before applying the limit; preserve recent and trending order.
2. Compute `has_live_data` at response time from provenance and current settings.
3. Ensure demo mode never marks a symbol live solely because the curated catalog
   contains it.
4. Ensure Deriv real symbols become live only when Deriv is enabled and has an
   app ID; Deriv synthetic symbols never become live.
5. Ensure provider-key and Deriv-setting changes affect the next request without
   requiring a process restart or catalog rebuild.
6. Add tests for demo mode, disabled providers, Deriv settings, snapshot entries,
   sorting, and stale recent symbols.

**Verify:** `uv run pytest tests/test_symbol_catalog_foundation.py tests/test_symbol_catalog_service.py tests/test_symbols.py -v`.

**Done when:** API capability labels are honest under every supported provider
configuration.

### Task 4: Finish frontend catalog filters and badges

**Depends on:** Task 3

**Files:**

- `frontend/types/index.ts`
- `frontend/lib/symbolApi.ts`
- `frontend/components/TickerSearch.tsx`
- `frontend/components/SymbolPicker.tsx`
- relevant frontend tests

**Steps:**

1. Replace local five-category filter unions with the shared nine-value asset
   class contract plus `all`.
2. Expose all supported classes in both selectors using readable labels.
3. Render `Listing only — no live data` for `has_live_data === false`.
4. Preserve backward compatibility by treating an omitted field as live, as the
   mapper already does.
5. Show the same badge after selecting a listing-only symbol.
6. Keep recent-symbol and watchlist behavior unchanged.

**Verify:** from `frontend/`, run `pnpm lint`, `pnpm format:check`,
`pnpm typecheck`, and the focused symbol API/component tests.

**Done when:** all nine classes are selectable and listing-only status is visible
wherever a symbol is displayed for selection.

### Task 5: Close catalog regression coverage

**Depends on:** Tasks 2–4

**Files:** existing backend and frontend catalog test files

**Steps:**

1. Add API tests for every asset-class filter and result ordering.
2. Add duplicate-precedence and snapshot-fallback tests.
3. Add live-capability tests for provider keys, demo mode, and Deriv flags.
4. Add frontend mapper and badge tests, including an old response with no
   `has_live_data` field.
5. Complete ticket 07: verify at the adapter boundary that `BTCUSD`, `ETHUSD`
   and `SOLUSD` request their Binance USDT pairs without changing catalog names.
6. Run the complete backend and frontend suites.

**Verify:** `uv run pytest -q` and `pnpm test` both pass.

**Done when:** the catalog acceptance criteria are covered at API/service/UI
seams, with no live provider calls in tests.

### Task 6: Complete and record the Phase A gate

**Depends on:** Task 5

**Files:**

- `docs/superpowers/plans/2026-10-04-phase-a-stabilize.md`
- `.audit/glorypicks-program.tsv` — update only through the approved gate workflow

**Steps:**

1. Run `pwsh scripts/verify_glorypicks.ps1`.
2. With demo enabled, check `/data`, `/signal`, and `/signal/{symbol}/ict` for
   source labels and confirm the matching dashboard badge. For a withheld plan,
   check the ICT Map payload and rendered panel for absence of actionable prices.
   With demo disabled and no reachable provider, confirm `503 provider_unavailable`;
   verify the stricter signal limit returns `429`.
3. Before the Compose gate, provide a writable, persistent SQLite data directory
   for the non-root backend and pass a private `SESSION_SECRET` via configuration.
    Compose now provides a named SQLite volume and explicit `DATABASE_PATH` and
    `SESSION_SECRET` configuration. Use a disposable volume: create a journal
    entry, recreate the backend, then read the same entry from the same profile.
   Check container health and users as well; `/health` alone does not write data.
4. With owner approval, create or update the PR for the current branch and confirm GitHub checks.
5. Record the exact commands and results in the audit trail only after all gate
   requirements pass.

**Verify:** local, live API, Docker, and CI evidence is available.

**Done when:** all required checks pass on the identified revision. Hand the
evidence to the audit owner; do not edit `.audit/` directly. Missing Docker or CI
evidence keeps the gate open and does not block independent session or backup work.

### Task 7: Verify two private sessions

**Depends on:** none; use disposable profiles and a temporary on-disk database.

**Status:** implementation complete. REST callers now resume only with signed
tokens; raw IDs cannot claim an existing session. WebSockets accept a signed
`session_token` for private alert delivery and ignore raw `session_id` identity
claims. Automated coverage includes foreign-record isolation, raw-ID rejection,
valid/invalid WebSocket scoping, and persistence after reopening SQLite.

**Files:**

- `backend/tests/test_session_cors.py` or a new focused session test
- `README.md`
- `docs/superpowers/specs/2026-12-05-personal-use-build.md` if behavior changes

**Steps:**

1. Add a test creating two server-issued sessions.
2. Create user-owned journal, watchlist, and alert records under each session.
3. Assert that each session lists only its own records and foreign identifiers
   return `404`.
4. Restart the backend with the same temporary database and signing secret. From
   the original browser profiles, verify both users can still read their own
   records and recent symbols, and shared signal history survives the restart.
5. Retain access for existing valid signed sessions while removing raw IDs as
   proof of identity. Verify private alert delivery with two browser sockets
   subscribed to the same ticker; bind delivery to the verified session and
   check that sockets without valid credentials receive no private events.
6. Document how the owner and partner retain separate browser sessions.

**Verify:** the focused session tests and the backend suite pass.

**Done when:** private two-user separation is demonstrated at the API boundary.

### Task 8: Add safe SQLite backup and restore

**Depends on:** none; use disposable fixture data.

**Status:** implementation complete. `scripts/backup_glorypicks.py` uses
SQLite's online backup API and `scripts/restore_glorypicks.py` validates and
atomically restores to a separate target without overwriting by default.

**Files:**

- `scripts/backup_glorypicks.ps1` or a cross-platform equivalent
- `scripts/restore_glorypicks.ps1` or a cross-platform equivalent
- `README.md`
- tests or a documented SQLite smoke check

**Steps:**

1. Use SQLite's backup API or an equivalent consistent-copy mechanism instead of
   copying a live WAL database file by hand.
2. Refuse to overwrite an existing restore target unless an explicit safe option
   is provided.
3. Return non-zero on missing source, invalid backup, or failed restore.
4. With WAL active, create two sessions with journal entries, watchlists,
   alerts/history and recent symbols, plus shared signal history. Restore to a
   new path, open it with the original test profiles and signing secret, and
   verify ownership and the latest committed change. Include invalid backup and
   existing-target failure cases; neither source nor target should be changed.
5. Document backup frequency, storage location, and restore procedure for the
   private users.

**Verify:** backup/restore smoke check plus backend tests pass.

**Done when:** a local database can be restored without risking the original.

### Task 9: Refresh private-use operations documentation

**Depends on:** Tasks 6–8

**Files:**

- `README.md`
- `AGENTS.md`
- `docs/GLOSSARY.md`
- `start.sh` if its command is stale

**Steps:**

1. Make the private-use scope and current status prominent.
2. Replace the active enterprise document chain with the personal-use spec and
   plan.
3. Document local startup, Docker startup, demo mode, provider keys, sessions,
   backup, restore, and known personal-use limitations. For separate devices,
   verify the partner's browser can reach both HTTP and WebSocket endpoints on
   the private host; `localhost` in that browser refers to the partner's device.
   Keep loopback as the default and document explicit private access settings.
4. Remove active claims that imply public SaaS, enterprise readiness, measured
   production readiness, or commercial data rights.
5. Preserve historical enterprise documents with superseded notices.

**Verify:** search active docs for enterprise-roadmap instructions and confirm
they point to the personal-use spec; run the full verification script.

**Done when:** a fresh contributor can understand the private target without
following obsolete enterprise instructions.

### Task 10: Final Shipwright review and handoff

**Depends on:** Tasks 1–9

**Files:** change set under review; no implementation file required

**Steps:**

1. Run `review-change` against the branch merge base with `main`.
2. Check the personal-use spec criterion by criterion.
3. Verify no synthetic-data, ownership, backup, or provider-failure regression.
4. Run `verification-before-completion` and record command outputs.
5. Prepare a handoff stating completed work, remaining optional enhancements, and
   any unavailable Docker/CI evidence.

**Verify:** all required checks are green and every unresolved item is explicit.

**Done when:** the private-use build is ready for owner review.

## Optional future personal enhancements

These are deliberately after the core completion target:

- Server-side alert evaluation while the browser is closed.
- Deterministic backtesting and measured setup performance.
- Portfolio and risk tracking.
- Additional market-intelligence features.
- PWA installability and push notifications.

Each enhancement needs its own spec and acceptance criteria before implementation.

## How to execute this plan

Use Shipwright `build-ticket` and `verify-live` for implementation, `security-pass`
for the session and backup boundaries, and `review-change` before owner handoff.

1. Catalog Tasks 1–5 are complete on `main`.
2. Operations Tasks 7–9 are implemented on the current operations branch.
3. Run Task 6's live API, Docker, and CI evidence on suitable environments.
4. Finish with Task 10 and obtain owner approval before any merge or release
   action.
