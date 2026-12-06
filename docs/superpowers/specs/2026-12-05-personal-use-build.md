# Spec: GloryPicks personal-use build

Status: active roadmap; personal-use scope accepted, detailed checks proposed for implementation
Related: `docs/decisions/0002-personal-use-scope.md`, `docs/superpowers/specs/2026-11-29-universal-ticker-catalog.md`, `docs/superpowers/specs/2026-11-28-deriv-market-data-adapter.md`

## Problem

GloryPicks already contains the core dashboard, signal engine, ICT Map, Trade
Plans, journal, alerts, watchlists, provider adapters, and local SQLite
persistence. The remaining work is spread across an unfinished universal ticker
catalog, an unrecorded Phase A gate, and missing private-use operating details
such as backup and restore.

The earlier enterprise roadmap is broader than the actual use case. The owner
and their partner need a dependable private workspace, not a public SaaS
platform.

## Goal

Complete a reliable private GloryPicks workspace for the owner and their partner,
with honest market-data labels, usable symbol discovery, persistent local data,
documented backup and restore, and a repeatable green verification gate.

## User stories and acceptance criteria

### 1. As a private user, I want the existing trading workspace to remain honest

- Given `DEMO_MODE=true`, when candles, signals, or ICT Maps are returned, then
  every response identifies the synthetic source and the dashboard visibly labels
  it.
- Given providers are unavailable and `DEMO_MODE=false`, when market data is
  requested, then the API returns `503` with `code: "provider_unavailable"` and
  does not substitute synthetic candles.
- Given a Trade Plan does not pass its gates, when the ICT Map is rendered, then
  actionable entry, stop, and target values remain withheld.

### 2. As a private user, I want to find symbols across the supported asset classes

- Given a catalog search, when the query and optional asset-class filter are
  applied, then results are deduplicated, ordered by asset class and symbol, and
  capped by the requested limit.
- Given a symbol has no configured live provider, when it appears in search, then
  it carries `has_live_data: false` and the UI shows `Listing only — no live data`.
- Given a listing-only symbol is selected with real providers disabled, when data
  is requested, then the existing honest `503 provider_unavailable` response is
  returned.
- Given the provider catalog cannot be refreshed, when search runs, then the
  committed snapshot and curated entries still make search usable.

### 3. As the owner and partner, we want separate private sessions

- Given two server-issued sessions, when each user creates or lists journals,
  watchlists, and alerts, then each user sees only their own records.
- Given an unknown or foreign record identifier, when the other session requests
  it, then the API returns `404` without exposing the record.
- A browser without a valid signed credential cannot resume an existing user's
  session using a raw ID. When both browsers follow the same ticker, each receives
  only its own private alert events; an unverified socket receives none.
- Given the backend restarts, when either session returns, then SQLite-backed
  journal, watchlist, alert, recent-symbol, and signal-history data remains
  available.
- Existing browser sessions resume with a signed token; raw session IDs cannot
  claim an existing user's records. WebSocket alert events are delivered only
  to sockets presenting a valid signed session token.

### 4. As a private user, I want the application to be easy to run

- Given the documented local setup is followed, when the backend and frontend
  start, then the health endpoint, dashboard, API requests, and WebSocket path
  are usable without modifying source files.
- Given the project is run with Docker on a Docker-enabled host, when the compose
  stack starts, then both services become healthy and run as their configured
  non-root users.
- Given a disposable Compose deployment, when either user writes a journal entry
  and the backend container is recreated with the same data volume and signing
  secret, then that user's browser can still retrieve the entry.
- Compose mounts a persistent SQLite data volume and passes `DATABASE_PATH` and a
  private `SESSION_SECRET` to the non-root backend process.
- Given the environment has no provider keys, when local development needs sample
  data, then enabling `DEMO_MODE=true` is sufficient and the UI labels the data.

### 5. As the owner, I want to protect the private local data

- Given a SQLite database path, when the backup command is run, then it creates a
  restorable backup without committing credentials or runtime database files.
- Given a valid backup, when restore is performed against a separate path, then
  the restored database contains the expected sessions and user-owned records,
  including the latest committed change while SQLite was using WAL.
- Given a backup or restore fails, then the command exits non-zero and leaves the
  original database untouched.
- Backup and restore use SQLite's online backup API, validate integrity, and
  refuse accidental destination overwrites.

### 6. As the owner, I want confidence before calling the private build complete

- Given a source change, when the local verification script runs, then frontend
  lint, formatting, typecheck, tests, audit, and build plus backend lint,
  formatting, mypy, tests, and audit all pass.
- Given the live API gate is run, then the provider failure, provenance, and rate
  limit behavior match this spec.
- Given a reviewable change, when Shipwright review is performed, then the spec,
  project conventions, unhappy paths, and security-sensitive behavior have
  evidence before the change is called complete.

## Test seams

- Backend API: `/data`, `/signal`, `/signal/{symbol}/ict`, `/symbols/search`,
  journal, watchlist, and alert endpoints.
- Backend services: `SymbolService` with injected fetchers and clock;
  `fetch_candles()` and provider-chain selection; session-scoped persistence.
- Frontend: `symbolApi` mapping, catalog filters, listing-only badges, and data
  source labels.
- Operational commands: `scripts/verify_glorypicks.ps1`, local API smoke checks,
  Docker Compose health checks, and the backup/restore command.

## Decisions that constrain the build

- SQLite remains the system of record for the current private-use target.
- Server-issued signed sessions remain the identity boundary. Client-selected
  tier or premium prefixes must never grant access.
- The backend owns analysis. The frontend renders backend contracts and does not
  recreate ICT logic or Trade Plan gating.
- Synthetic data is available only through the documented demo boundary and is
  always labelled by source.
- Deriv remains opt-in, with synthetic Deriv instruments gated by `DEMO_MODE`.
- Keep dependencies and commands on pnpm/Node 24 and uv/Python 3.12.
- New work uses tests at the narrowest useful public seam before implementation.

## Out of scope

- Public SaaS deployment or support.
- Neon Postgres, Redis, Stripe billing, organizations, enterprise roles, SAML,
  OIDC federation, SCIM, SOC 2, public compliance programs, and enterprise SLAs.
- Commercial redistribution or licensing of market data.
- Multi-worker or multi-region operation.
- Rewriting ICT detection or Trade Plan gating without a separate product spec.
- Building every possible asset class into a live feed; listing-only catalog
  entries remain acceptable when clearly labelled.

## Open questions

- Which authoritative free list should expand the illustrative bond and
  fixed-income snapshot? Owner decision before catalog expansion.
- Should Deriv synthetic indices remain `index` or become `derivative`? Owner
  decision before changing the catalog contract.
- Should server-side alert evaluation continue as a future personal enhancement?
  Decide after the catalog and operational baseline are complete.
