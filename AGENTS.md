# AGENTS.md

Read this first. It is the source of truth for how to work in this repo. Keep it under about 250 lines; longer reference material lives in `docs/agents/reference.md`.

Use the nearest AGENTS.md for local conventions. Root boundaries apply throughout the repo.

## What this is

GloryPicks is a real-time trading-signals dashboard for retail discretionary traders who use ICT (Inner Circle Trader) and Smart Money Concepts methods. It detects ICT structures from candles, blends them into a multi-timeframe signal (Swing or Scalp style), builds an ICT Map and a Trade Plan that is withheld unless its gates pass, streams prices and alerts over WebSockets, and keeps a trade journal.

What matters most right now: completing the private personal-use build for the owner and their partner. The active scope is defined in `docs/decisions/0002-personal-use-scope.md`, the acceptance criteria are in `docs/superpowers/specs/2026-12-05-personal-use-build.md`, and the active plan is `docs/superpowers/plans/2026-12-05-personal-use-build.md`. The Phase A implementation record remains useful historical context; its final gate still needs to be recorded. The current branch is finishing the universal ticker catalog and its provider/runtime/UI gaps.

## Stack

- **Frontend:** Next.js 16 (App Router), React 19, TypeScript 5.9, Tailwind CSS 4, Zustand, TradingView Lightweight Charts, Radix primitives, Lucide icons. Node 24, pnpm 11 (pinned in `packageManager`). Tests with Vitest.
- **Backend:** Python 3.12 (pinned, `>=3.12,<3.13`), FastAPI, Pydantic 2, pydantic-settings, pandas, numpy, httpx, slowapi. Dependencies managed by uv with a committed `backend/uv.lock`. Lint and format with Ruff, types with mypy (strict), tests with pytest.
- **Data providers:** Finnhub (stocks and forex), Binance (crypto), Alpha Vantage, plus a synthetic `DemoAdapter`.
- **Storage:** SQLite via `backend/app/db.py` (default path data/glorypicks.db relative to the backend working directory, set by `DATABASE_PATH`). SQLite remains the system of record for the current private-use target.
- **Hosting:** local machine or private network. `docker-compose.yml` exists for local runs.

## Map

| Path | What lives there |
|---|---|
| `backend/app/main.py` | FastAPI entry point; registers every router |
| `backend/app/routers/` | HTTP and WebSocket endpoints (health, data, signal, websocket, watchlist, alerts, journal, symbols) |
| `backend/app/services/` | Business logic behind the routers |
| `backend/app/engine/` | Signal engine: ICT and SMC strategies, kill zones, ICT Map builder, Trade Plan |
| `backend/app/adapters/` | Market-data provider adapters, REST and WebSocket |
| `backend/app/models/` | Pydantic models, the API contracts |
| `backend/app/auth.py`, `backend/app/db.py`, `backend/app/config.py` | Signed session tokens, SQLite persistence, settings from env |
| `backend/tests/` | pytest suite; `backend/tests/conftest.py` gives each test an in-memory database |
| `frontend/app/` | Pages: dashboard (`frontend/app/page.tsx`), journal and settings; `frontend/app/globals.css` holds the design tokens |
| `frontend/components/` | Feature components; `frontend/components/ui/` is the in-house design-system kit |
| `frontend/lib/` | Store (`frontend/lib/store.ts`), API clients, helpers; unit tests in `frontend/lib/__tests__/` |
| `frontend/hooks/`, `frontend/types/` | WebSocket hooks, shared types |
| `docs/` | Review, specs and plans (`docs/superpowers/`), implementation reports |
| `.github/workflows/` | `.github/workflows/backend.yml` and `.github/workflows/frontend.yml`, the CI gate |

Treat old status and roadmap snapshots as historical. Prefer the code and CI for current commands.

## Architecture and data

- **UI design** — Preserve Ledger from `frontend/DESIGN_SYSTEM.md`, including the theme tokens in `frontend/app/globals.css` and layout in `frontend/app/ledger.css`. Record approved new screen designs in the root DESIGN.md after selection.
- **Layers** — FastAPI routers resolve the session and parse requests. Services own persistence and call the engine for analysis. The frontend renders the returned contracts.
- **Data shapes** — Pydantic watchlist inputs and responses live in `backend/app/models/watchlist.py`. See the adjacent alert, journal and symbol modules for their contracts.
- **Schema changes** — SQLite table initialization lives in `backend/app/db.py`. Test upgrades with an existing database as well as a fresh one because CREATE TABLE IF NOT EXISTS leaves existing tables unchanged.
- **Units** — Watchlists use UTC times from `backend/app/utils/time.py` and IDs with a wl_ prefix followed by eight UUID hex digits.
- **Example to copy** — Follow create_watchlist in `backend/app/routers/watchlist.py` through `backend/app/services/watchlist_service.py` to get_database in the SQLite module.

## Commands

2026-12-12 Ledger checks: `pnpm test` (73), lint, format:check, typecheck and build passed with the local pnpm workaround below. Backend pytest (261), Ruff lint/format and mypy passed. For pytest, set `ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001` in the test process. Browser checks used the local demo feed on port 3100.

2026-12-11 spot check. Backend test_api.py passed 20 tests and frontend utils.test.ts passed 21. Other verification notes below reflect earlier runs.

Every command below was run from this checkout on 2026-11-28 and passed; CI last passed on `main` at commit `c4b5c45` (2026-11-07). Local environment caveats follow the tables.

Backend, run from `backend/`:

| Task | Command |
|---|---|
| Install | `uv sync --locked --group dev` |
| Run locally | `uv run uvicorn app.main:app --reload` (port 8000; docs at `/docs`) |
| Test (all) | `uv run --locked pytest tests/ -v --tb=short` |
| Test (one file) | `uv run pytest tests/test_api.py -v` |
| Lint | `uv run --locked ruff check app tests` |
| Format | `uv run ruff format app tests` (CI checks with `ruff format --check app tests`) |
| Type check | `uv run --locked mypy app/ --ignore-missing-imports` |
| Build | none; the backend runs from source |

CI sets `FINNHUB_API_KEY=test_key` and `ALPHAVANTAGE_API_KEY=test_key` for pytest. Do the same locally if a test needs a key. The dev server starts and serves `GET /health` with HTTP 200; locally the body says `status: unhealthy` because Binance returns 451 from this network, which is provider reachability, not a startup failure.

Frontend, run from `frontend/`:

| Task | Command |
|---|---|
| Install | `pnpm install --frozen-lockfile` |
| Run locally | `pnpm dev` (port 3000) |
| Test (all) | `pnpm test` |
| Test (one file) | `pnpm vitest run lib/__tests__/utils.test.ts` |
| Lint | `pnpm lint` |
| Format | `pnpm format` (CI checks with `pnpm format:check`) |
| Type check | `pnpm typecheck` |
| Build | `pnpm build` (CI sets `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_WS_URL`) |

Local caveats found by running the commands on 2026-11-28:

- This machine has Node 22.21.1 and pnpm 12.18.0 on PATH; inside `frontend/`, pnpm 11.28.4 is selected by `packageManager`, so commands pass with an `Unsupported engine` warning. CI uses Node 24.
- This checkout is on an exFAT `E:` drive, which cannot create symlinks: plain `pnpm install --frozen-lockfile` fails with `ERR_PNPM_EISDIR`. Locally use `pnpm install --frozen-lockfile --config.node-linker=hoisted --force`, and prefix run commands with `--config.verify-deps-before-run=false` (for example `pnpm --config.verify-deps-before-run=false lint`) to stop pnpm's pre-run install repeating the symlink error. Neither workaround changes tracked files; CI on a normal filesystem needs neither.
- Port 3000 is occupied locally by an unrelated Next.js app, so `pnpm dev --port 3100` was used to verify the dev server. `pnpm dev -- --port 3100` does not work: the `--` is passed to Next as a directory argument.
- `next dev` generates untracked `frontend/AGENTS.md` and `frontend/CLAUDE.md`; this root `AGENTS.md` stays the source of truth.

Resolved in Phase A (2026-11-28): the Dockerfiles and compose file now build multi-stage non-root images with healthchecks (Task 11), and `scripts/verify_glorypicks.ps1` runs the CI checks plus dependency audits (Task 10). `start.sh` still uses the older `docker-compose up --build -d`; prefer `docker compose up --build`. Bun scripts were removed; no Bun toolchain is in use. Docker verification remains unavailable on this machine.

## Conventions

- One package manager per side: pnpm for the frontend, uv for the backend. Never add npm, Bun or pip lockfiles or commands, because decisions D1 and D2 settled this.
- Python 3.12 and Node 24 everywhere, because mixed versions broke CI before.
- Every new backend function has full type hints; mypy runs in strict mode and CI fails on any error.
- Routers stay thin: an endpoint in `backend/app/routers/`, its contract in `backend/app/models/`, its logic in `backend/app/services/` or `backend/app/engine/`, and the router registered in `backend/app/main.py`. Pattern examples are in `docs/agents/reference.md`.
- The backend owns analysis. The frontend displays signals, maps and plans; it never computes them, because the product spec says so.
- A Trade Plan stays withheld unless its gates pass. Never fill a Neutral result with another style's signal, because the product promise is explainable, honest output.
- Identity comes from the server-signed session token (`backend/app/auth.py`), and tier comes from the database. Never trust a client-chosen id or tier. The current identity boundary is for two private users; public multi-tenant authentication is out of scope.
- Frontend: use Ledger tokens from `frontend/app/globals.css` (CSS custom properties) and the `cn()` helper; no arbitrary Tailwind values. Use monospace for data columns and axes, Georgia for the main quote and gauge. See `frontend/DESIGN_SYSTEM.md` for both themes.
- Frontend state: read from the Zustand store with selectors, not the whole store.
- Backend tests use the in-memory database from `backend/tests/conftest.py`. A new test session id must be added to `KNOWN_TEST_SESSIONS`, or the signed-session check rejects it.
- Commit messages follow Conventional Commits (`fix(ci): ...`, `build(frontend): ...`), as recent history does.

## Boundaries

Never do these without a human's explicit yes:

- Merge to the main branch outside the Autopilot authorization below.
- Change anything in production, or run against production data.
- Edit or delete migrations that have already shipped.
- Add, remove or upgrade a dependency without running `vet-dependency`.
- Commit secrets, credentials, or personal data.
- Commit a `.env` file, or put a real `SESSION_SECRET` or provider key anywhere in the repo. This repo is public.
- Change ICT detection logic or Trade Plan gating rules outside a spec that calls for it.
- Present synthetic `DemoAdapter` data as real market data, or widen the demo fallback. Synthetic candles are only reachable through `DEMO_MODE`, and every response carries its `source`; keep it that way.
- Edit `.audit/`, `.harness/` or the memories directory; other agent tools write those files.
- Change the CI workflows in a way that makes the gate weaker.

## Decisions

- Personal-use scope and roadmap: `docs/decisions/0002-personal-use-scope.md`, `docs/superpowers/specs/2026-12-05-personal-use-build.md`, and `docs/superpowers/plans/2026-12-05-personal-use-build.md`.
- Tooling and data-honesty decisions from the historical Phase A work remain active: pnpm and Node 24, Python 3.12 and uv, server-side tiers, `DEMO_MODE`-only synthetic data, and source provenance on responses. Neon Postgres, Neon Auth, Redis, and enterprise foundation decisions are superseded for the current scope.
- The product contracts in `docs/superpowers/specs/2026-08-30-product-first-phases-design.md`: ICT Map, the three-state Trade Plan, and the backend owning analysis.
- New decision records go in `docs/decisions/` (see Shipwright settings).

## Shipwright settings

Use Shipwright for this project. For work involving data or several tickets, run `design-solution` after `write-spec` and before `cut-tickets`. Record the design in the spec. For changes to permissions, money, personal data, storage, public interfaces or security, get approval on a short plan before implementation and include `security-pass` in review.

- Specs live in: `docs/superpowers/specs/` (existing specs stay there)
- Plans live in: `docs/superpowers/plans/`
- Tickets live in: `docs/tickets/`, grouped by feature. The personal-use plan links to existing catalog tickets and defines the remaining operations work.
- Decisions live in: `docs/decisions/` for new records; earlier decisions are the D-numbered tables in the specs
- Glossary: `docs/GLOSSARY.md`
- Handoffs and retros: `docs/handoffs/`, `docs/retros/`
- Main branch: `main` (the workflows also name `develop`, which does not exist)
- Sync style: unknown
- Autopilot: on
- Autopilot cap: off
- Parallel lanes: up to 3

For new or reshaped screens outside the approved design, run `prototype-ui` after `write-spec` and before technical design or ticketing. Show two or three distinct clickable prototypes and pause for the user to choose, even during autopilot. Only then document the choice, link it from the spec and UI tickets, and implement it. For changes already covered, follow the approved design directly. Use `ui-check` to verify changed screens and accessibility before review.

## Autopilot

For a sequential multi-ticket build, start Shipwright `autopilot` by default. Announce the scope first. A single ticket requires an explicit autopilot request. Parallel work uses `run-lanes` with human review.

Starting an autopilot build authorizes commits, pushes to its ticket branches, PR creation, squash merges of eligible tickets and deletion of those branches after confirmed merge. This replaces the previous manual approval requirement only for these steps. Keep all other project boundaries and host protections. Risky changes still require plan approval and a separate merge approval.

Work in dependency order from current main. Run `build-ticket`, `verify-live` as applicable, `ui-check` for screen changes, `review-change`, `security-pass` where required and `ship-it`. Mark the ticket done in its PR. Merge only when the latest reviewed commit is current with main and every check passes. Never bypass checks or force-push. If CI is absent, run the full suite on the synced branch immediately before merging and disclose that no CI ran. Verify main and post-merge checks before starting the next ticket.

- "Pause autopilot" stops before the next merge. Leave the PR open. "Resume autopilot" rechecks the gates before continuing.
- "Build these tickets with autopilot off" requires manual merge approval for this run. The next build uses the project default.
- Stop for blockers, flaky checks, unresolved code conflicts, three identical failures in a row or about 45 minutes without progress. Save the build report in the handoffs folder on pause, stop or completion.
- "Roll back the last ticket" invokes `rollback` through a revert PR. Confirm the target and follow the risk gates.

## Lessons

Short rules learned the hard way. Newest last. Format: "Do X when Y, because Z. (date)". Fold duplicates; promote repeat lessons into Conventions.

- Run Ruff, mypy, ESLint and Prettier before calling work done, not just the tests, because a green local test run once hid a red CI gate. Run Ruff over `app tests`, not just `backend/app/`, because CI checks both and a test-only lint/format error blocked the gate. (2026-10-04, updated 2026-11-29, scope: repo, review: 2027-06-11)
- Re-run every command in this file after any change and record the date and result in Commands, because an unrun command list is a trap. (2026-11-28, scope: repo, review: 2027-06-11)
