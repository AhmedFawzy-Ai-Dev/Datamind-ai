# Implementation Status

**Last updated:** 2026-12-01 · **Current phase:** Phase 5 — Production Preparation ✅ (full stack + **live Gemini** verified end-to-end; see "Live stack verification" below)

This file is the single source of truth for what is actually built. Nothing is marked complete without evidence (passing tests / working command).

## Phase status

| Phase | State | Notes |
|---|---|---|
| 0 — Architecture & Environment | ✅ Complete (approved) | Planning docs in `docs/` |
| 1 — Core AI MVP | ✅ Complete | Upload→question→validated SQL→execute→grounded answer |
| 2 — Application Foundation | ✅ Complete | Backend (36 tests) + Next.js frontend (8 routes, builds clean on Next 16.4) |
| 3 — Advanced AI | ✅ Complete | Stats + ML + viz + RAG + report agent (MD/PDF, grounded); 66 tests, 3 migrations |
| 4 — Evaluation & Security | 🟡 In progress | 58-case benchmark, offline eval runner + API + CLI, SSRF guard, security test suite (86 tests). Live-LLM eval + load tests pending |
| 5 — Production Preparation | ✅ Complete | Compose stack verified live (4 services healthy, PG migrations, Qdrant RAG round-trip, 86 tests on the 3.12 image); CI, demo data, docs. 3 deploy bugs fixed |

## What exists in the repo right now

**Planning (Phase 0):** `README.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`,
`docs/SECURITY.md`, `docs/DEVELOPMENT_PLAN.md`, `.env.example`.

**Backend MVP (Phase 1)** under `apps/api/`:
- `app/providers/` — provider abstraction (base, pricing/cost, Gemini live, mock) + factory
- `app/ingestion/` — CSV load (encoding/date detection) + profiling (schema, stats, quality score)
- `app/services/` — DuckDB-backed dataset registry + run orchestration (sync + SSE)
- `app/security/` — SQLGlot AST guard, deterministic numeric-grounding validator, log redaction
- `app/agents/` — supervisor (intent + plan) and SQL agent (NL→SQL, bounded repair)
- `app/graph/` — typed LangGraph state, budgets, nodes, StateGraph builder
- `app/api/routes.py`, `app/main.py` — FastAPI `/api/v1` (health, datasets, chat, chat/stream)
- `tests/` — 30 tests (SQL guard, profiling, DuckDB exec, validation, mocked e2e + SSE)
- `Dockerfile` (3.12, test + runtime stages), `requirements*.txt`, `pyproject.toml`
- `sample_data/retail_sales.csv` — demo dataset

**Application foundation (Phase 2)** under `apps/api/`:
- `app/db/` — SQLAlchemy `Base`, mixins, engine/session factory (Postgres-first `JSONB`; SQLite-capable)
- `app/models/` — users, workspaces, workspace_members, datasets, chat_sessions, messages, agent_runs
- `app/security/` — Argon2id passwords, JWT access/refresh, auth + workspace-authorization deps
- `app/services/` — auth, workspace, session services; persistent dataset service (metadata in DB, bytes in storage, DuckDB lazy-load); `storage.py` (local, S3-ready seam)
- `app/api/` — routers: `auth`, `workspaces`, `datasets`, `sessions`, `chat` (sync + SSE); aggregated in `routes.py`
- `migrations/` — Alembic env + `0001_initial` (validated up/down)
- `tests/` — now **36 tests**: + auth, workspace isolation, persistence, authed e2e

## Phase 2 (backend) — evidence

- **Tests:** `36 passed`; **ruff:** `All checks passed!`; **Alembic:** `upgrade head` and `downgrade base` run cleanly (scratch SQLite).
- Covered: register/login/me/refresh, bad-password + missing-token rejection, cross-user workspace & dataset isolation (404, no existence leak), chat persists user+assistant messages + run, fabricated-number blocking still enforced end-to-end.
- Added deps: sqlalchemy 2.1.9, alembic 1.20.1, argon2-cffi 25.1.0, pyjwt 2.15.1, email-validator 2.4.0 (psycopg[binary] in requirements for the Postgres runtime; tests use SQLite).

**Frontend (Phase 2b)** under `apps/web/` (Next.js App Router + TypeScript + Tailwind v4 + TanStack Query + Plotly):
- `app/` — landing, login, register, dashboard, workspace, dataset detail/profiling, streaming chat
- `lib/` — typed API client, JWT storage, POST-SSE streaming helper, shared types
- `components/` — auth guard, nav, UI primitives, Plotly chart (dynamic, SSR-safe), data table
- `Dockerfile` (standalone), `next.config.ts`, `tsconfig.json`, `.env.local.example`

## Phase 2 (frontend) — evidence

- `npm install` → 284 packages, **0 vulnerabilities**.
- `npm run build` → **compiled successfully, TypeScript passed, all 8 routes generated**, standalone output. Next.js **16.4.6**, React 19.3, Tailwind 4.3, on Node 26.5.
- Chat page consumes real APIs: live agent-stage monitor via POST-SSE, grounded answer with validation badge, executed SQL, auto-built Plotly chart, and results table.

**Advanced analytics (Phase 3a)** under `apps/api/`:
- `app/tools/analysis_tools.py` — typed stats: describe, missing values, correlation, group-aggregate, IQR outliers, Welch t-test
- `app/tools/ml_tools.py` — regression, classification, clustering, anomaly detection, forecast — leak-safe splits + a naive baseline for every task
- `app/tools/viz_tools.py` + `app/schemas/viz.py` — validated `ChartSpec` builder; every plotted value checked against the grounded set
- `app/tools/results.py` — unified `ToolResult` (summary + groundable numbers + table + metrics)
- `app/agents/python_agent.py`, `ml_agent.py` — LLM picks a typed tool + params; the tool runs deterministically (no arbitrary code)
- `app/graph/` — capability routing (data_query→SQL, statistics→Python, prediction→ML), unified evidence→validation, `build_viz` node, MemorySaver checkpointing

## Phase 3a — evidence

- **Tests:** `54 passed` (+18: analysis tools, ML tools, viz spec+validation, multi-agent routing e2e); **ruff:** `All checks passed!`
- The numeric-validation gate now spans all agents: ML/stats answers are grounded against the exact figures the deterministic tools computed; fabrication is blocked for statistics the same way as for SQL.
- ML tools always report a **naive baseline** beside the model and label predictions as uncertain, not guaranteed.
- Added deps: scipy 1.18.1, scikit-learn 1.9.1, statsmodels 0.15.0 (in `requirements.txt`).

**RAG (Phase 3b)** under `apps/api/`:
- `app/retrieval/` — `embeddings.py` (deterministic mock + lazy Google/OpenAI), `chunking.py`, `vector_store.py` (in-memory cosine + Qdrant backend, workspace-isolated)
- `app/ingestion/documents.py` — text extraction for TXT/MD/PDF/DOCX
- `app/services/document_service.py` — ingest → chunk → embed → store; lazy re-index; workspace-scoped retrieval
- `app/agents/rag_agent.py` — deterministic retrieval + citations; retrieved text framed as UNTRUSTED DATA (prompt-injection defense)
- `app/models/document.py` + `migrations/0002_documents.py`; `app/api/documents.py` router
- graph: capability `document` → `rag_agent`; shared draft/validate with a RAG-specific answer prompt that requires inline citations

## Phase 3b — evidence

- **Tests:** `62 passed` (+8: chunking, mock embeddings, vector-store search + workspace isolation, RAG agent injection framing, document-question e2e with citations, no-documents graceful failure, cross-user document isolation); **ruff:** clean; **migrations** 0001→0002 up/down verified on SQLite.
- Document numeric claims are grounded against figures that actually appear in the retrieved chunks — fabrication is blocked for document answers too.
- Retrieval is deterministic (no LLM call); the embedder and vector store are pluggable (mock + in-memory for CI, Google/OpenAI + Qdrant for prod).
- Added deps: pypdf 7.2.0, python-docx 1.2.0, qdrant-client 1.20.0.

**Report agent (Phase 3c)** under `apps/api/`:
- `app/services/report_service.py` — assembles a session's validated runs into an executive report; LLM narrative re-checked by the grounding gate, with a deterministic fallback; Markdown + PDF (reportlab) from a shared section model
- `app/models/report.py` + `migrations/0003_reports.py`; `app/schemas/report.py`; `app/api/reports.py` (generate, list, get, export `?format=md|pdf`)

## Phase 3c — evidence

- **Tests:** `66 passed` (+4: report with provenance + capability-labeled sections, Markdown + PDF export (`%PDF-` verified), narrative grounding gate with deterministic fallback, 409 when no analyses); **ruff:** clean; **migrations** 0001→0003 up/down verified on SQLite.
- The report separates observed facts / statistical findings / predictions / document insights / recommendations, carries query + citation provenance, and **cannot introduce an ungrounded number** (falls back to validated findings).
- Added dep: reportlab 5.1.3.

**Evaluation & Security (Phase 4)** under `apps/api/`:
- `app/evaluation/` — bundled benchmark datasets (`data/*.json`, 58 cases), `metrics.py` (recall@k/precision@k/MRR), `evaluators.py` (SQL safety, numeric tolerance, RAG retrieval), `runner.py` (offline aggregation)
- `app/security/ssrf.py` — host validation blocking loopback/private/link-local (incl. cloud metadata)
- `app/api/evaluations.py` — `GET /api/v1/evaluations/offline` (auth'd) for the eval dashboard
- `scripts/run_eval.py` — CLI report (+ `--json`); `docs/EVALUATION.md`
- tests: `test_evaluation.py`, `test_security.py`

## Phase 4 — evidence (offline, deterministic)

- **Tests:** `86 passed` (+20: evaluation harness + security controls); **ruff:** clean.
- **Benchmark run (this environment):** 58 cases · SQL safety accuracy **1.0**, unauthorized-rejection **1.0** · numeric accuracy **1.0** · retrieval recall@2 **0.95**, MRR **1.0** (precision@2 0.5 is the ceiling when most queries have one relevant doc).
- Security controls tested: SSRF (7 host cases), path traversal, SQL injection/destructive rejection, upload-size limit, numeric-fabrication blocking across all agents, cross-workspace isolation.
- Added dep: reportlab already present; no new runtime deps (SSRF uses stdlib).

**Production preparation (Phase 5)** at the repo root / `apps/`:
- `docker-compose.yml` — Postgres 17, Qdrant, API, web; health checks + volumes; mock mode by default
- `apps/api/docker-entrypoint.sh` — runs `alembic upgrade head` on Postgres, then serves; `apps/web` ships a Next.js standalone image
- `.github/workflows/ci.yml` — backend (ruff lint + format check, mypy advisory, pytest, migration up/down), frontend (typecheck + build), offline evaluation artifact, dependency audits
- `sample_data/` — `retail_sales.csv`, `business_policies.md` (RAG KB), `demo_questions.md` (DuckDB-verified answers)
- Docs: `docs/DEPLOYMENT.md`, `docs/AGENT_WORKFLOW.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, refreshed `README.md`

## Phase 5 — evidence

- Backend after repo-wide `ruff format`: **ruff lint clean, format check clean (112 files), 86 tests pass**.
- Frontend build verified earlier on Next 16.4.6; migration chain 0001→0003 verified up/down.
- Demo answers computed from `retail_sales.csv` with DuckDB (ground truth): total sales 10648.14; North 5230.75 / West 2201.50 / South 2160.39 / East 1055.50; 12 orders; 37 units.
- **Not executed:** `docker compose up` and live Postgres/Qdrant/LLM — the Docker daemon was offline. The Compose/CI/entrypoint are written and internally consistent; running the stack is the recommended first readiness check.

## Live stack verification (2026-12-01, `docker compose up`)

Verified against the running stack (Docker 29.9.3):
- **Containers:** postgres (healthy), qdrant (up), api (healthy), web (up).
- **Postgres:** Alembic migrations 0001→0003 ran on `PostgresqlImpl`; all 10 tables present.
- **Qdrant:** ready; one collection per workspace (`ws_<id>`) — tenant isolation at the vector layer; live ingest→embed→upsert→**search** round-trip returns the indexed chunk.
- **API:** `/health` 200, OpenAPI 19 paths, Swagger UI 200. Live flow: register→login→me→workspace→CSV upload (12 rows, quality 100)→document ingest (2 chunks)→session→chat (graph runs, SSE 6 events, user+assistant messages persisted)→evaluation endpoint (58 cases, SQL/numeric 1.0). Report→409 with no analysis; cross-workspace access→404.
- **Tests on the canonical 3.12 image:** `86 passed`. Locked versions incl. langgraph 1.2.25, langchain-core 1.8.5, duckdb 2.0.1, pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1, statsmodels 0.15.0, qdrant-client 1.20.0, reportlab 5.1.3.

### Deploy bugs found and fixed during live verification
1. **Web image** `COPY /app/public` failed (no `public/`) → added `apps/web/public/.gitkeep` + `apps/web/.dockerignore`.
2. **Storage volume permission** — API runs as non-root but `/data/storage` was root-owned → `PermissionError` on upload. Fixed: create + `chown` `/data/storage` in the image before dropping privileges (fresh named volume inherits ownership).
3. **Qdrant point IDs** — `"docid:index"` strings rejected (Qdrant needs int/UUID) → `QdrantVectorStore` now uses deterministic `uuid5` point IDs with the original id in the payload.

### Live LLM verification (real Gemini, user-supplied key) ✅
With `LLM_PROVIDER=google`, `LLM_MODEL=gemini-flash-lite-latest`, `EMBEDDING_PROVIDER=google`, `EMBEDDING_MODEL=models/gemini-embedding-001`:
- **SQL:** "total sales by region" → Gemini wrote the SQL, guard validated + capped it, DuckDB executed, grounded=True, numbers match ground truth exactly (North 5230.75 / West 2201.5 / South 2160.39 / East 1055.5); ~$0.0002/run.
- **Statistics:** "correlation between sales and units" → routed to the Python agent, grounded=True (r=0.1147).
- **RAG:** "refund window in days" → routed to the document agent, grounded=True, **cited** `business_policies.md`, answer "within 30 days [1]" (live `gemini-embedding-001`, dim 3072).
- **Report:** generated from the session's validated runs; **PDF export** 200 (3512 bytes).

### Fixes made during live verification
1. **Gemini package** `langchain-google-genai` added (own Docker layer + hardened pip timeout/retries) so the default provider works in-image.
2. **Embedding model/dim** — `text-embedding-004` is retired (404); default is now `models/gemini-embedding-001` and the embedder **probes its true dimension** (3072) instead of a hardcoded 768 (which would break Qdrant).
3. **Graceful degradation** — a provider error (429/503/timeout) now returns a clear retriable message + a recorded failed run instead of a raw 500 (chat and SSE paths).
4. **Model id drift** — `gemini-2.5-flash`/`gemini-3.8-flash` were retired/rate-limited for this key; `gemini-flash-lite-latest` works. `.env` should pin current, available ids.

## Phase 1 — evidence

- **Tests:** `30 passed` (pytest), **ruff:** `All checks passed!`
  - Run on a host Python **3.14** venv because the Docker daemon was not running at build time.
  - Canonical path is the **Python 3.12** Docker image (`--target test`); it is ready but not yet built (Docker Desktop engine was offline). Build it to produce the authoritative 3.12 lockfile.
- **Resolved versions observed (3.14 venv, informational):** fastapi 0.165.0, langgraph 1.2.24,
  langchain-core 1.8.5, duckdb 2.0.1, sqlglot 30.36.0, pandas 3.1.2, numpy 2.5.5, pydantic 2.14.4.
- **MVP acceptance (DEVELOPMENT_PLAN §2):** criteria 1–13 implemented and covered by tests,
  including fabricated-number blocking and bounded SQL repair.

## Environment (verified 2026-12-01)

| Tool | Host version | Decision |
|---|---|---|
| Python | 3.14.6 | Backend targets **3.12 in Docker**; host used for tooling only |
| pip | 26.1.2 | — |
| Node | 26.5.0 | OK for Next.js (will pin LTS in image) |
| npm | 11.17.0 | — |
| Docker | 29.9.3 | Available ✅ |
| Docker Compose | v5.7.0 | Available ✅ |
| Git | 2.55.0 | Available (repo not yet initialized) |

## Known issues / open items

- **3.12 Docker image not yet built** (Docker daemon offline during Phase 1). Tests were validated on a 3.14 host venv instead. Build the `--target test` image to confirm on 3.12 and emit the canonical lockfile.
- Model IDs/prices in docs are a **dated snapshot**; re-verify against official provider pages before locking config.
- Live Gemini provider path is implemented but **not exercised in CI** (mocked). Validate with a real key via an explicit opt-in run before relying on it.
- Frontend build is verified, but **not yet run end-to-end against a live API in a browser** (no browser automation in this environment). The API contract is matched to the backend; a manual smoke test (`npm run dev` + the running API) is the remaining check.
- Default dev DB is **SQLite** (`DATABASE_URL`); production uses Postgres via Alembic. The `0001_initial` migration is validated on SQLite but **not yet run against a live Postgres** (Docker daemon offline).
- Default `JWT_SECRET_KEY` is a dev placeholder — must be overridden in any real deployment.
- DuckDB analytical data is **process-local** and rebuilt from stored files on demand; a restart reloads lazily (fine for single-node dev; clustering is a later concern).
- Only **CSV** dataset upload is wired for the analytical path; document ingestion (PDF/DOCX/TXT/MD) is live via the RAG path.
- The frontend has **no documents or reports UI yet** (upload/list docs, generate/download reports) — backend endpoints exist; frontend pages are a follow-up.
- Vector store defaults to **in-memory** (process-local, rebuilt from storage on demand); set `QDRANT_URL` for durable production retrieval. The live Qdrant/Google/OpenAI-embedding paths are implemented but exercised with mocks in CI, not against live services.
- Checkpointing uses an in-process **MemorySaver** (per-run recovery); durable cross-process recovery needs the `langgraph-checkpoint-postgres` swap noted in the builder.
- The frontend renders SQL/stats results + charts; it does not yet surface **ML metrics** (answer text shows; a metrics panel is a small follow-up).
- Git repository is not initialized yet; license not selected (Apache-2.0 proposed).

## Change log

- **2026-12-01** — Phase 0 planning & architecture docs created; environment inspected; approved.
- **2026-12-01** — Phase 1 Core AI MVP: provider abstraction, CSV ingestion + profiling, DuckDB, SQLGlot guard, LangGraph supervisor + SQL agent, deterministic numeric validation, chat API + SSE.
- **2026-12-01** — Phase 2 backend: PostgreSQL/SQLAlchemy models + Alembic, Argon2 + JWT auth, workspaces with membership authorization + isolation, persistent datasets/sessions/messages/runs, chat wired through auth/workspace/session. 36 tests pass; ruff clean; migration validated up/down.
- **2026-12-01** — Phase 2b frontend: Next.js (App Router) + Tailwind v4 + TanStack Query + Plotly. Auth, dashboard, workspace, dataset profiling, and streaming chat (SSE + chart + validation badge). `npm run build` passes clean on Next 16.4.6.
- **2026-12-01** — Phase 3a advanced analytics: typed Python statistical tools, ML agent (leak-safe + naive baselines), validated visualization specs, unified evidence→validation across all agents, capability-based routing, and graph checkpointing. 54 tests pass; ruff clean.
- **2026-12-01** — Phase 3b RAG: document ingestion (TXT/MD/PDF/DOCX), chunking, pluggable embeddings (mock + Google/OpenAI) and vector store (in-memory + Qdrant), workspace-isolated retrieval with citations, injection-safe framing, documents API, capability routing to the RAG agent. 62 tests pass; ruff clean; migration 0002 added and validated.
- **2026-12-01** — Phase 3c report agent: assembles validated runs into an executive report (fact/stat/prediction/document/recommendation sections + provenance), grounding-gated narrative with deterministic fallback, Markdown + PDF export, reports API. 66 tests pass; ruff clean; migration 0003 added and validated. Phase 3 complete.
- **2026-12-01** — Phase 4 (partial): 58-case benchmark suite, deterministic evaluation framework (SQL/numeric/retrieval) with runner + CLI + auth'd API endpoint, SSRF guard, and a security test suite (SSRF, traversal, injection, limits, fabrication, isolation). 86 tests pass; ruff clean; eval metrics reported from executed runs.
- **2026-12-01** — Phase 5 (artifacts): Docker Compose stack, migrate-on-start entrypoint, GitHub Actions CI, demo datasets with verified answers, full production docs + README refresh, repo-wide ruff-format normalization. 86 tests pass; lint + format clean. Full stack run pending a live Docker daemon.
