# 0002: Personal-use project scope

Status: accepted
Date: 2026-12-05

## Context

GloryPicks is being built for private use by the owner and their partner. The
previous roadmap was written as if the product would become a public,
commercial SaaS application. That led to enterprise requirements such as Neon,
Redis, billing, organizations, SSO, SOC 2, commercial data licensing, and
public-service operations being treated as prerequisites for the current build.

The application still needs trustworthy market-data handling, durable local
data, separated user sessions, reliable startup, and repeatable verification.
Those needs can be met without building a public multi-tenant platform.

## Decision

The current GloryPicks target is a private personal-use application for the
owner and their partner. The active roadmap is the personal-use build spec and
plan in:

- `docs/superpowers/specs/2026-12-05-personal-use-build.md`
- `docs/superpowers/plans/2026-12-05-personal-use-build.md`

The project will prioritize the existing dashboard, signals, ICT Map, Trade
Plans, watchlists, alerts, journal, symbol catalog, provider provenance, local
persistence, backups, and private local or private-network operation.

Neon Postgres, Redis, Stripe billing, organization management, enterprise SSO,
SCIM, SOC 2, commercial data licensing, public SaaS operations, and enterprise
support processes are out of scope for the current completion target. They may
be reconsidered only if the owner later changes the product scope.

The enterprise-readiness documents remain historical evidence of earlier
analysis. They are superseded as the active roadmap, not deleted or rewritten.

## Options considered

1. **Continue the enterprise roadmap:** maximizes future SaaS readiness, but
   delays useful private functionality and adds infrastructure the current users
   do not need.
2. **Use a personal-use roadmap (chosen):** keeps the existing SQLite and local
   deployment model while completing the trust and reliability work that matters
   for two users. It does not provide a public multi-tenant operating model.
3. **Stop after the current feature set:** avoids more work, but leaves the
   catalog, backup, startup, and final verification gaps unresolved.

## Consequences

Easier: the application can remain small, local, and understandable; SQLite is
an acceptable system of record for the current users; provider integrations can
remain opt-in; and work can focus on practical workflows.

Harder: the system must still protect the two users' sessions, preserve data
across restarts, document backup and restore, and clearly distinguish real and
synthetic data. A later public or commercial launch would require a separate
reassessment and likely a new foundation phase.

Watch for: accidentally reintroducing enterprise requirements into active plans,
describing the private application as production-ready or public SaaS, or
presenting synthetic or unlicensed provider data as suitable for public use.
