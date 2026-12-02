# DataMind AI — Development Plan

**Status:** Phase 0 proposal · **Last updated:** 2026-12-01

Covers the implementation roadmap, MVP acceptance criteria, local resource requirements, and estimated API costs for development.

---

## 1. Roadmap (phases & exit criteria)

Each phase ends with a report: what was built, files changed, commands run, **actual** test results, known issues, security notes, how to run it, and the next phase. No phase is marked complete without passing its exit criteria.

### Phase 0 — Architecture & Environment ✅ (this deliverable)
Inspect env, verify compatibility, design architecture/agents/graph/schema, threat model, roadmap, estimates, MVP criteria. **Exit:** owner approves this plan.

### Phase 1 — Core AI MVP (gated on approval)
FastAPI skeleton · provider abstraction (Gemini first) · CSV ingestion + profiling · DuckDB registration · typed LangChain tools · LangGraph supervisor + SQL agent · deterministic result validation · basic chat API · initial tests.
**Exit:** end-to-end works — *Upload CSV → ask question → validated SQL generated → executed read-only → result verified → grounded answer*, with passing unit/integration tests and no fabricated numbers.

### Phase 2 — Application Foundation
PostgreSQL + Alembic · auth (register/login/JWT) · workspaces + membership authz · persistent sessions/messages · dataset management APIs · Next.js frontend · streaming (SSE) chat UI · interactive charts.
**Exit:** a user can register, create a workspace, upload a dataset, chat with streaming answers and charts, and see history persisted.

### Phase 3 — Advanced AI
RAG agent + Qdrant + citations · Python analytical tools · ML agent (baselines + leak-safe splits) · visualization agent (validated specs) · report agent (PDF/MD) · advanced routing · checkpoint recovery · sandbox for arbitrary Python.
**Exit:** document Q&A with citations, statistical + ML analyses, generated reports, recoverable runs — all behind the validation gate.

### Phase 4 — Evaluation & Security
≥50 benchmark cases (incl. adversarial/ambiguous/invalid) · LangSmith integration · evaluation dashboard · security tests (prompt injection, SQL, SSRF, traversal, cross-workspace) · performance tests · failure-recovery tests.
**Exit:** reproducible eval suite runs in CI; security tests pass; metrics reported from real runs only.

### Phase 5 — Production Preparation
Dockerfiles + Compose · CI/CD (format/lint/type/test/build/security) · full docs · demo datasets + verified demo questions · performance tuning · final integration tests · portfolio README with screenshots & real eval results.
**Exit:** `docker compose up` brings up the full stack; CI green; docs complete.

```mermaid
gantt
  title Indicative sequencing (effort-relative, not calendar-committed)
  dateFormat X
  axisFormat %s
  section Core
  Phase 1 MVP        :0, 5
  section App
  Phase 2 Foundation :5, 5
  section Advanced
  Phase 3 Advanced AI:10, 6
  section Hardening
  Phase 4 Eval+Sec   :16, 4
  Phase 5 Prod       :20, 4
```

## 2. MVP acceptance criteria (Phase 1 — the approval target for "working")

**Functional**
1. Upload a CSV; system validates it, infers schema, profiles it (null %, dupes, types, quality score), registers it in DuckDB, returns a preview.
2. Ask a natural-language question about that CSV.
3. Supervisor classifies intent and produces a structured plan; routes to the SQL agent only when appropriate (not every agent every time).
4. SQL agent generates SQL from schema, it passes AST validation, executes read-only with row/time limits, and the executed SQL is returned with the answer.
5. Deterministic validation cross-checks every number in the answer against the recorded query result; unmatched numbers block the answer.
6. The grounded answer is returned with the evidence (the result table) attached.

**Non-functional / guardrails**
7. Graph enforces max steps, max tool calls, max tokens, and a wall-clock timeout.
8. Invalid/destructive SQL is rejected; a bounded repair loop handles fixable errors; unfixable failures return a clear error, never a fabricated answer.
9. Token usage and estimated cost are recorded per run.
10. No secrets appear in logs, errors, or tool traces.

**Testing**
11. Unit tests for SQL guard (accept valid SELECT, reject DDL/DML/multi-statement/unauthorized tables), profiling, and the validation gate.
12. Integration test for the full upload→question→validated-answer path with a **mocked** LLM (deterministic CI).
13. A numeric-correctness test comparing agent output against a hand-computed expected value on a fixture dataset.

MVP is "done" only when 1–13 pass with real (non-fabricated) test output.

## 3. Local resource requirements (16 GB RAM dev box)

Target: everything runs locally without a GPU. LLMs are cloud APIs; embeddings are cloud by default (a local embedding option can be added later but is not required).

| Service | Approx RAM | Notes |
|---|---|---|
| PostgreSQL (Docker) | 150–300 MB | app metadata only |
| Qdrant (Docker) | 300–700 MB | grows with vectors; demo KB is small |
| Redis (optional) | ~50 MB | only if/when jobs/caching justified |
| FastAPI + workers | 400–800 MB | pandas/duckdb memory depends on dataset size |
| DuckDB | scales with query | columnar/lazy; chunked for big files |
| Next.js dev server | 400–700 MB | hot reload |
| Python sandbox | capped (e.g. 256–512 MB) | only during arbitrary-code runs |

**Verdict:** comfortably fits 16 GB if you run the frontend dev server and backend together with Postgres + Qdrant in Docker. Guidance: keep dev datasets modest (tens of MB), rely on DuckDB's lazy execution, and don't run the sandbox and heavy ML training simultaneously. No GPU required for any core feature; ML uses classical scikit-learn/statsmodels models that train on CPU in seconds for demo-scale data.

## 4. Estimated API costs for development

> **Snapshot — verify before locking.** Model lineups and prices change monthly. Figures below are per **1,000,000 tokens**, gathered 2026-12-01 from provider/aggregator pages, and must be re-checked against official pricing before committing them to config. Models are **env-configured, never hardcoded**.

| Provider | Role | Example model (verify) | ~Input $/M | ~Output $/M |
|---|---|---|---|---|
| Google Gemini | cheap routing/dev default | Flash-tier | ~0.10–0.30 | ~0.40–2.50 |
| Google Gemini | heavier reasoning | Pro-tier | ~1.25–2.00 | ~10–12 |
| Google Gemini | embeddings | Gemini embedding | ~0.15–0.20 | n/a |
| OpenAI | embeddings (alt) | text-embedding-3-small / large | ~0.02 / ~0.13 | n/a |
| Anthropic | high-quality (opt-in) | Haiku / Sonnet / Opus tiers | ~0.10 / ~2 / ~4 | ~0.50 / ~10 / ~20 |

**Why dev cost stays low**
- Gemini Flash-tier default + generous free tier covers most low-volume dev.
- Deterministic nodes (validation, routing, aggregation, chart specs) make **zero** LLM calls.
- Data minimization: only schemas/samples/aggregates sent, so prompts stay small.
- CI tests mock the LLM — **no API spend in CI**. Live-provider eval is a separate, explicitly opt-in run.

**Rough dev-phase budget:** typical interactive questions use a few thousand to low-tens-of-thousands of tokens each. At Flash-tier prices that is a fraction of a cent to a few cents per question. Expect **single-digit dollars** of spend for normal development if you default to Gemini Flash and reserve Pro/Opus-tier models for occasional quality checks. Embeddings for the small demo KB cost well under $1 total. (Re-estimate once real usage and current prices are known.)

**Cost controls to implement:** per-run token budget, per-workspace usage metering (`usage_records`), configurable model per task-tier, and a hard cap that aborts a run before it exceeds budget.

## 5. Dependency verification plan

Because the host runs Python 3.14 but the backend targets 3.12-in-Docker, pins are finalized **in-container**:

1. Build the `python:3.12-slim` backend image with the proposed top-level deps (see [ARCHITECTURE.md §8](ARCHITECTURE.md#8-technology-stack--pinned-versions)).
2. Run `uv lock` (or `pip-compile`) **inside the image** to resolve a mutually compatible set; commit the lockfile.
3. Smoke-import the full stack (langchain/langgraph/pandas/numpy/scipy/sklearn/statsmodels/duckdb/qdrant-client) and run a tiny LangGraph to confirm the modern API surface.
4. Repeat for the frontend with a committed `package-lock.json`/`pnpm-lock.yaml`.
5. Only then mark versions as "verified & pinned" in [IMPLEMENTATION_STATUS.md](../IMPLEMENTATION_STATUS.md).

## 6. Risks & mitigations

| Risk | Mitigation |
|---|---|
| LLM/model churn breaks hardcoded names | Env-configured models; verification step before lock |
| numpy 2.x vs scientific-stack incompatibility | Resolve in-container; pin after smoke test; fall back to numpy 1.26 line if needed |
| LangChain v1 API drift | Target a single minor line; integration test the graph; avoid deprecated constructors |
| Over-engineering / too many agents | Determinism-first rule; agents added only when a function won't do |
| Cost overruns in dev | Flash default, token budgets, mocked-LLM CI |
| Scope creep | Hard phase gates with explicit exit criteria and owner approval |

## 7. What happens next

On approval of this plan, Phase 1 begins with: repo scaffolding (per structure in ARCHITECTURE §11), the 3.12 Docker image + in-container dependency lock, the provider abstraction (Gemini), CSV ingestion + DuckDB, the SQL agent + guard, the LangGraph supervisor, the deterministic validation gate, the chat API, and the Phase-1 test suite — delivered as the end-to-end MVP in §2.
