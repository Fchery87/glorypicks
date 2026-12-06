# Agent reference

Longer reference material that `AGENTS.md` links to. Most of it moved here from the earlier `AGENTS.md` (version 1.0.0, February 2026). Lines that no longer matched the code were corrected or removed, as noted below.

## Code patterns

### Frontend component

```tsx
"use client"; // client components only

import { cn } from "@/lib/utils";

interface ComponentProps {
  className?: string;
  children?: React.ReactNode;
}

export function Component({ className, children }: ComponentProps) {
  return <div className={cn("base-styles", className)}>{children}</div>;
}
```

### Zustand selectors

```ts
const symbol = useStore((state) => state.symbol);
const setSymbol = useStore((state) => state.setSymbol);
```

### Backend router

```python
from fastapi import APIRouter

from app.models import SomeModel
from app.services.some_service import some_service

router = APIRouter(prefix="/endpoint", tags=["Tag"])


@router.get("")
async def get_items() -> list[SomeModel]:
    return some_service.list()
```

Register the router in `backend/app/main.py`. Services now persist through `app/db.py` (SQLite) rather than holding plain dicts.

### Adding a UI component

1. Create the file in `frontend/components/ui/`.
2. Use design tokens from `frontend/app/globals.css`.
3. Keep styling minimal and consistent with `frontend/DESIGN_SYSTEM.md`.

### Adding an API endpoint

1. Router in `backend/app/routers/`.
2. Pydantic models in `backend/app/models/`.
3. Logic in `backend/app/services/` (or `backend/app/engine/` for analysis).
4. Register the router in `backend/app/main.py`.
5. Tests in `backend/tests/`.

## API reference

The live list is at `http://localhost:8000/docs` when the backend runs. This summary was taken from `backend/app/routers/` on 2026-11-28.

- **Health:** `GET /health`
- **Data:** `GET /data?symbol=AAPL&interval=15m&limit=200` (intervals `15m`, `1h`, `1d`)
- **Signals:** `GET /signal?symbol=AAPL&style=swing|scalp`, `GET /signal/{symbol}/history`, `GET /signal/{symbol}/ict`, `GET /killzone`, `GET /killzone/all`
- **Watchlist:** `GET|POST /watchlist`, `GET|PUT|DELETE /watchlist/{id}`, `POST|DELETE /watchlist/{id}/symbols/{symbol}`
- **Alerts:** `GET|POST /alerts`, `GET /alerts/history`, `GET /alerts/stats`, `GET|PUT|DELETE /alerts/{id}`, `POST /alerts/{id}/reset`
- **Journal:** under `/journal`: trades (list, open, create, get, patch, close, delete, attach signals), `trades/import`, `trades/export`, `statistics`, `analytics`, `review-metrics`, `tier-limits`, `patterns`
- **Symbols:** `GET /symbols/search`, `GET /symbols/recent`, `POST /symbols/recent/{symbol}`, `GET /symbols/trending`

### WebSocket

Connect to `ws://localhost:8000/ws?symbol=AAPL`. Message shapes:

```ts
{ type: "price", symbol: "AAPL", price: 150.25, ts: 1234567890 }
{ type: "candle", symbol: "AAPL", interval: "15m", candle: { ... } }
{ type: "signal", symbol: "AAPL", payload: { ... } }
```

## Environment

Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.local`. Never commit either.

Backend settings (see `backend/app/config.py` for the full list and defaults):

- `FINNHUB_API_KEY`, `ALPHAVANTAGE_API_KEY`: optional; if no provider returns candles, requests return `503 provider_unavailable`. Only `DEMO_MODE=true` enables synthetic candles.
- `PROVIDER_PRIORITY`, `DEFAULT_PROVIDER`
- `ALLOWED_ORIGINS`: CORS origins, defaults to localhost 3000 and 3001
- `DATABASE_PATH`: SQLite file
- `SESSION_SECRET`: signs session tokens; the default is for local development only and must be replaced anywhere real
- `CACHE_ENABLED`, `CACHE_TTL_SECONDS`, `LOG_LEVEL`
- `ENABLE_*`: feature flags for individual ICT features

Frontend: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`.

## Performance guidelines

Frontend:

- Use `useCallback` and `useMemo` for expensive work.
- Virtualize long lists.
- Load the chart client-side only.
- Debounce search inputs (300 ms).

Backend:

- Keep I/O async.
- Cache signal calculations.
- Batch WebSocket broadcasts.

## Troubleshooting

- **Backend won't start:** check Python 3.12, run `uv sync --locked --group dev`, check `backend/.env`, check port 8000.
- **Frontend build errors:** run `pnpm install --frozen-lockfile`, clear `frontend/.next/`, check Node 24.
- **WebSocket issues:** check the backend is on port 8000, check `ALLOWED_ORIGINS`, check the browser console, then `curl http://localhost:8000/health`.

## What changed from the earlier AGENTS.md

- Bun, npm and `requirements.txt` instructions were replaced with pnpm and uv, which CI uses.
- The colour palette and typography list were removed. They described an older design; the current tokens are in `frontend/app/globals.css` and the design language is `frontend/DESIGN_SYSTEM.md` (v3).
- The "Production-Ready" status line was removed; the enterprise-readiness review found it was not true.
- The old security list was removed where its claims exceeded what the code did. The October enterprise review is a historical snapshot; the [personal-use plan](../superpowers/plans/2026-12-05-personal-use-build.md) tracks remaining work.
- The production checklist was removed; Phase A Task 14 defines the release gate.
