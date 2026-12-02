# DataMind AI — Web (frontend)

Next.js (App Router) + TypeScript + Tailwind v4 + TanStack Query + Plotly. Consumes the
real `/api/v1` backend — auth, workspaces, datasets, and streaming chat.

## Run

```bash
cp .env.local.example .env.local      # set NEXT_PUBLIC_API_URL (default http://localhost:8000)
npm install
npm run dev                           # http://localhost:3000
```

The API must be running (see `apps/api`). Register an account, create a workspace,
upload a CSV, start an analysis, and ask questions.

## Pages

| Route | Purpose |
|---|---|
| `/` | Landing |
| `/login`, `/register` | Auth (JWT stored client-side) |
| `/dashboard` | Workspaces list + create |
| `/workspaces/[id]` | Datasets (upload/list) + start/resume analyses |
| `/workspaces/[id]/datasets/[datasetId]` | Schema, column profile, quality score, preview |
| `/workspaces/[id]/sessions/[sessionId]` | Streaming chat: live agent stages, grounded answer, SQL, chart, results table, validation badge |

## Notes

- Streaming uses `fetch` + `ReadableStream` (POST SSE) since `EventSource` can't send auth headers.
- Charts are built client-side from result rows for Phase 2; the Phase 3 visualization agent
  will supply validated chart specs.
- `npm run build` produces a standalone server (see `Dockerfile`).
