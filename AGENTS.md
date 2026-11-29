# AGENTS.md

Read this first. It is the source of truth for how to work in this repo. Keep it under about 250 lines; longer reference material lives in `docs/agents/reference.md`.

## What this is

GloryPicks is a real-time trading-signals dashboard for retail discretionary traders who use ICT (Inner Circle Trader) and Smart Money Concepts methods. It detects ICT structures from candles, blends them into a multi-timeframe signal (Swing or Scalp style), builds an ICT Map and a Trade Plan that is withheld unless its gates pass, streams prices and alerts over WebSockets, and keeps a trade journal.

What matters most right now: making it enterprise ready. The direction is set in `docs/superpowers/specs/2026-10-04-enterprise-readiness-design.md`, the evidence is in `docs/ENTERPRISE_READINESS_REVIEW_2026-10.md`, and the active plan is `docs/superpowers/plans/2026-10-04-phase-a-stabilize.md`. Phase A Tasks 1 to 4 are on `main` (commit, uv, pnpm, static gate). Tasks 5 to 12 (deterministic demo data, one market-data service with provenance and 503, no client-side Premium toggle, rate limits and WebSocket/Content-Length controls, a demo-data badge, a local verify script matching CI plus audits, multi-stage non-root containers with healthchecks, and hardened CI with CodeQL, Renovate and SHA-pinned actions) are complete on `feat/phase-a-demo-mode`; Task 13 (repository hygiene and truthful docs) is next and needs the owner to confirm the license first.

## Stack

- **Frontend:** Next.js 16 (App Router), React 19, TypeScript 5.9, Tailwind CSS 4, Zustand, TradingView Lightweight Charts, Radix primitives, Lucide icons. Node 24, pnpm 11 (pinned in `packageManager`). Tests with Vitest.
- **Backend:** Python 3.12 (pinned, `>=3.12,<3.13`), FastAPI, Pydantic 2, pydantic-settings, pandas, numpy, httpx, slowapi. Dependencies managed by uv with a committed `uv.lock`. Lint and format with Ruff, types with mypy (strict), tests with pytest.
- **Data providers:** Finnhub (stocks and forex), Binance (crypto), Alpha Vantage, plus a synthetic `DemoAdapter`.
- **Storage:** SQLite via `backend/app/db.py` (default path `data/glorypicks.db`, set by `DATABASE_PATH`). The spec's target is Neon Postgres with Neon Auth (decision D3); that move has not happened.
- **Hosting:** unknown. `docker-compose.yml` exists for local runs.

## Map

| Path | What lives there |
|---|---|
| `backend/app/main.py` | FastAPI entry point; registers every router |
| `backend/app/routers/` | HTTP and WebSocket endpoints (health, data, signal, websocket, watchlist, alerts, journal, symbols) |
| `backend/app/services/` | Business logic behind the routers |
| `backend/app/engine/` | Signal engine: ICT and SMC strategies, kill zones, ICT Map builder, Trade Plan |
| `backend/app/adapters/` | Market-data provider adapters, REST and WebSocket |
| `backend/app/models/` | Pydantic models, the API contracts |
| `backend/app/auth.py`, `db.py`, `config.py` | Signed session tokens, SQLite persistence, settings from env |
| `backend/tests/` | pytest suite; `conftest.py` gives each test an in-memory database |
| `frontend/app/` | Pages: dashboard (`page.tsx`), `journal/`, `settings/`; `globals.css` holds the design tokens |
| `frontend/components/` | Feature components; `ui/` is the in-house design-system kit |
| `frontend/lib/` | Store (`store.ts`), API clients, helpers; unit tests in `lib/__tests__/` |
| `frontend/hooks/`, `frontend/types/` | WebSocket hooks, shared types |
| `docs/` | Review, specs and plans (`docs/superpowers/`), implementation reports |
| `.github/workflows/` | `backend.yml` and `frontend.yml`, the CI gate |

Root-level status files (`STATUS.md`, `MISSING_FEATURES.md`, `ROADMAP_REMAINING.md`, `SECURITY_*.md`, `BUN_*.md` and similar) are older snapshots. Several predate the move to pnpm and uv. Trust the code and CI over them.

## Commands

Every command below was run from this checkout on 2026-11-28 and passed; CI last passed on `main` at commit `c4b5c45` (2026-11-07). Local environment caveats follow the tables.

Backend, run from `backend/`:

| Task | Command |
|---|---|
| Install | `uv sync --locked --group dev` |
| Run locally | `uv run uvicorn app.main:app --reload` (port 8000; docs at `/docs`) |
| Test (all) | `uv run --locked pytest tests/ -v --tb=short` |
| Test (one file) | `uv run pytest tests/test_api.py -v` |
| Lint | `uv run --locked ruff check app/` |
| Format | `uv run ruff format app/` (CI checks with `ruff format --check app/`) |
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

Broken, found by reading the files (not executed locally, so the errors below are from inspection, not a run):

- `docker compose up --build`: **broken.** `backend/Dockerfile` copies `requirements.txt`, which no longer exists, and uses Python 3.11. `frontend/Dockerfile` uses Bun with no Bun lockfile. Phase A Task 11 replaces both.
- `start.sh` and `start-bun.ps1`: wrap the broken paths above. `start.sh` runs `docker-compose up --build -d`; `start-bun.ps1` requires Bun and starts the backend with `python -m app.main` instead of uvicorn.
- `scripts/verify_glorypicks.ps1`: runs `npm` and plain `python -m pytest`, not pnpm and uv, and skips Ruff, mypy, ESLint and Prettier. It is not the CI gate. Phase A Task 10 fixes it.

## Conventions

- One package manager per side: pnpm for the frontend, uv for the backend. Never add npm, Bun or pip lockfiles or commands, because decisions D1 and D2 settled this.
- Python 3.12 and Node 24 everywhere, because mixed versions broke CI before.
- Every new backend function has full type hints; mypy runs in strict mode and CI fails on any error.
- Routers stay thin: an endpoint in `routers/`, its contract in `models/`, its logic in `services/` or `engine/`, and the router registered in `main.py`. Pattern examples are in `docs/agents/reference.md`.
- The backend owns analysis. The frontend displays signals, maps and plans; it never computes them, because the product spec says so.
- A Trade Plan stays withheld unless its gates pass. Never fill a Neutral result with another style's signal, because the product promise is explainable, honest output.
- Identity comes from the server-signed session token (`app/auth.py`), and tier comes from the database. Never trust a client-chosen id or tier, because that was the Premium spoof (review finding C2).
- Frontend: use design tokens from `frontend/app/globals.css` (CSS custom properties) and the `cn()` helper; no arbitrary Tailwind values. Monospace for prices and numbers. The current design language is `frontend/DESIGN_SYSTEM.md` (v3).
- Frontend state: read from the Zustand store with selectors, not the whole store.
- Backend tests use the in-memory database from `conftest.py`. A new test session id must be added to `KNOWN_TEST_SESSIONS`, or the signed-session check rejects it.
- Commit messages follow Conventional Commits (`fix(ci): ...`, `build(frontend): ...`), as recent history does.

## Boundaries

Never do these without a human's explicit yes:

- Merge to the main branch.
- Change anything in production, or run against production data.
- Edit or delete migrations that have already shipped.
- Add, remove or upgrade a dependency without running `vet-dependency`.
- Commit secrets, credentials, or personal data.
- Commit a `.env` file, or put a real `SESSION_SECRET` or provider key anywhere in the repo. This repo is public.
- Change ICT detection logic or Trade Plan gating rules outside a spec that calls for it.
- Present synthetic `DemoAdapter` data as real market data, or widen the demo fallback. Synthetic candles are only reachable through `DEMO_MODE`, and every response carries its `source`; keep it that way.
- Edit `.audit/`, `.harness/` or `memories/`; other agent tools write those files.
- Change the CI workflows in a way that makes the gate weaker.

## Decisions

- Decisions D1 to D11 in `docs/superpowers/specs/2026-10-04-enterprise-readiness-design.md`: pnpm and Node 24, Python 3.12 and uv, Neon Postgres and Neon Auth, the `AuthVerifier` boundary, server-side tiers, `DEMO_MODE`-only synthetic data, and foundation work before new features.
- The product contracts in `docs/superpowers/specs/2026-08-30-product-first-phases-design.md`: ICT Map, the three-state Trade Plan, and the backend owning analysis.
- New decision records go in `docs/decisions/` (see Shipwright settings).

## Shipwright settings

- Specs live in: `docs/superpowers/specs/` (existing specs stay there)
- Plans live in: `docs/superpowers/plans/`
- Tickets live in: unknown. GitHub Issues has no tickets; Phase A work is tracked as task checklists in the plan file.
- Decisions live in: `docs/decisions/` for new records; earlier decisions are the D-numbered tables in the specs
- Glossary: `docs/GLOSSARY.md` (not written yet)
- Handoffs and retros: `docs/handoffs/`, `docs/retros/`
- Main branch: `main` (the workflows also name `develop`, which does not exist)
- Sync style: unknown
- Agents may merge their own PRs: no
- Parallel lanes: up to 3

## Lessons

Short rules learned the hard way. Newest last. Format: "Do X when Y, because Z. (date)". Fold duplicates; promote repeat lessons into Conventions.

- Run Ruff, mypy, ESLint and Prettier before calling work done, not just the tests, because a green local test run once hid a red CI gate. (2026-10-04)
- Re-run every command in this file after any change and record the date and result in Commands, because an unrun command list is a trap. (2026-11-28)
