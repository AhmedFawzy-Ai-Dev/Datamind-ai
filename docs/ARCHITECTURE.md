# DataMind AI — Architecture

**Status:** Phase 0 proposal · **Last updated:** 2026-12-01

This document is the architecture proposal, the technology compatibility assessment, the agent/graph design, and the recommended dependency versions. It is the primary artifact to review before Phase 1.

---

## 1. Design principles

1. **LLMs orchestrate; deterministic code computes.** The model chooses tools, writes SQL, and explains results. It does not invent numbers. Every figure shown to a user traces to a recorded tool output.
2. **A validation gate is mandatory, not advisory.** The graph cannot reach "final answer" without passing deterministic checks. An LLM judge may *assist* but is never the sole decider of numeric correctness.
3. **Bounded everything.** Max graph steps, max tool calls, max tokens, max retries, wall-clock timeouts, output-size caps. No unbounded loops.
4. **Fewer agents, more functions.** A node is a plain deterministic function unless it genuinely needs reasoning. Extra LLM calls are a cost and a failure surface, not a feature.
5. **Untrusted by default.** Retrieved documents, uploaded files, DB contents, and model outputs are data, never instructions. Secrets never enter agent context.
6. **Workspace is the isolation boundary.** Every row, file, vector, and query is scoped to a workspace and authorized per request.
7. **Degrade gracefully, never fake success.** On failure the system reports what failed and why; it does not fabricate a plausible answer.

## 2. System context

```mermaid
graph TB
  U[User / Browser] -->|HTTPS + SSE| WEB[Next.js Frontend]
  WEB -->|REST /api/v1 + SSE| API[FastAPI Backend]
  API --> ORCH[LangGraph Orchestrator]
  API --> PG[(PostgreSQL<br/>app metadata)]
  API --> OBJ[(Object store<br/>local / S3)]
  ORCH --> DUCK[(DuckDB<br/>analytical engine)]
  ORCH --> QDR[(Qdrant<br/>vectors)]
  ORCH --> SBX[Python Sandbox<br/>isolated container]
  ORCH -->|provider abstraction| LLM[LLM Providers<br/>Gemini / OpenAI / Anthropic]
  ORCH -.optional, redacted.-> LS[LangSmith]
  API --> REDIS[(Redis<br/>cache / jobs — when justified)]
  API --> EXTDB[(External user DBs<br/>read-only, opt-in)]
```

## 3. Component responsibilities

- **Frontend (Next.js):** pages, auth session handling, SSE consumption for live agent progress, interactive Plotly charts rendered from validated JSON specs. Renders only server-provided data.
- **API (FastAPI):** auth, authorization, request validation, persistence, rate limiting, correlation IDs, SSE event bus, run lifecycle (create/cancel). Owns all DB writes.
- **Orchestrator (LangGraph):** the typed state machine that runs a question to a validated answer. Holds checkpoints, budgets, routing.
- **Tools layer (LangChain tools):** typed, deterministic callables — SQL execution, pandas analyses, ML routines, retrieval, chart-spec building. The agents' only way to touch data.
- **Providers layer:** vendor-agnostic chat + embeddings with structured output, tool calling, retries, token accounting, cost estimation.
- **Sandbox:** a separate hardened container for any arbitrary Python (opt-in). No network, no secrets, non-root, CPU/mem/time/output caps.

## 4. Request lifecycle (end to end)

```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI
  participant G as LangGraph
  participant T as Tools
  participant V as Validation
  U->>API: POST /chat (question, dataset_id)
  API->>G: start run (typed state, budgets)
  G->>G: input validation → intent classification
  G->>G: planning (structured plan)
  loop bounded steps
    G->>T: execute selected tool (SQL / stats / ML / RAG / chart)
    T-->>G: structured result (recorded)
    API-->>U: SSE event (stage, tool, status, tokens, cost)
  end
  G->>V: validate (deterministic cross-checks)
  alt checks fail & retries remain
    V-->>G: targeted correction request
  else checks pass
    V-->>G: approved
  end
  G->>API: final answer + citations + chart specs + metadata
  API-->>U: SSE final message + persisted run
```

## 5. Multi-agent design

The supervisor routes to the **minimum** set of specialists needed. Specialists are implemented as LangGraph subgraphs or tool-bound nodes; several "agents" in the spec are realized as deterministic tool nodes rather than extra LLM loops (see §6).

```mermaid
graph TD
  START((Question)) --> IV[Input validation]
  IV --> IC[Intent classification]
  IC --> SUP{Supervisor<br/>plan + route}
  SUP -->|schema/aggregation| SQL[SQL Agent]
  SUP -->|stats/EDA| PY[Python Analysis Agent]
  SUP -->|predict/forecast| ML[ML Agent]
  SUP -->|documents| RAG[RAG Agent]
  SQL --> AGG[Result aggregation]
  PY --> AGG
  ML --> AGG
  RAG --> AGG
  AGG --> VIZ[Visualization builder]
  VIZ --> VAL[Validation & Reflection]
  VAL -->|needs fix, retries left| SUP
  VAL -->|ok| REP[Report / final answer]
  REP --> END((Grounded answer))
```

| # | Agent | Kind | Core responsibility | Key guardrails |
|---|---|---|---|---|
| 1 | **Supervisor** | LLM | Intent, plan, route to minimal agents, decide stop, request clarification | Budget/iteration caps; must not run every agent |
| 2 | **SQL** | LLM + tools | NL→SQL, schema discovery, bounded repair, explain | AST validation (SQLGlot), read-only, row limit, timeout, schema allowlist, block DDL/DML |
| 3 | **Python Analysis** | Mostly deterministic tools | EDA, descriptive stats, correlation, distribution, outliers, hypothesis tests | Typed tools preferred; arbitrary code only in sandbox |
| 4 | **RAG** | LLM + retriever | Ingest, chunk, embed, retrieve, cite, ground | Workspace isolation, injection defense, citations required |
| 5 | **ML** | Deterministic + thin LLM | Regression/classification/cluster/anomaly/forecast, model compare | Leak-safe & chronological splits, naive baselines, uncertainty, no guarantees |
| 6 | **Visualization** | Deterministic | Choose chart type, emit validated JSON spec | Spec schema validation; axes/labels/data checked vs results |
| 7 | **Report** | LLM | Executive summary, findings, evidence, limitations, provenance | Must distinguish fact / stat / prediction / recommendation |
| 8 | **Validation & Reflection** | Deterministic + optional LLM | Cross-check numbers, citations, chart data; request corrections | Deterministic first; LLM never sole numeric judge; loop cap |

### 5.1 SQL safety pipeline

```
NL question
  → generate SQL (LLM, schema context only)
  → parse with SQLGlot (AST)
  → reject if: non-SELECT, multiple statements, DDL/DML, disallowed functions,
    tables/columns outside workspace allowlist, missing LIMIT (auto-inject cap)
  → execute on read-only connection with statement_timeout + row cap
  → on error: classify; bounded repair (≤N) with the error as feedback
  → return rows + the exact executed SQL (shown to user)
```

### 5.2 Validation gate (deterministic-first)

- **Numeric grounding:** every number in the draft answer must match a value in a recorded tool result within tolerance; unmatched numbers block the answer.
- **SQL result check:** re-derive row counts / aggregates from returned data where cheap.
- **Citation check:** each RAG claim maps to a retrieved chunk id that actually contains the support.
- **Chart consistency:** chart series values equal the underlying result rows.
- **Completeness:** does the answer address the asked question? If not → targeted correction (bounded).

## 6. LangGraph workflow

**Typed state** (`TypedState`, Pydantic/`TypedDict`):

```
run_id, user_id, workspace_id, session_id,
question, conversation_context,
data_sources[], dataset_schemas{}, intent,
plan{}, selected_agents[],
tool_calls[], intermediate_results{}, validation_results{},
error_history[], retry_counters{},
tokens_used, estimated_cost, elapsed_ms,
final_answer, citations[], viz_specs[]
```

**Nodes:** input validation → intent classification → planning → agent routing → tool execution → result aggregation → validation → correction → final response.

**Control features:** conditional routing on intermediate results; safe parallelism for independent read-only operations; persistent checkpoints (LangGraph checkpointer → Postgres) for session memory, recovery, and cancellation; human-in-the-loop interrupt before sensitive operations (e.g. connecting an external DB); hard caps on steps / tool calls / tokens / wall-clock.

**Determinism rule:** input validation, routing table lookups, result aggregation, numeric validation, and chart-spec assembly are plain functions — no LLM call where a function suffices.

**No chain-of-thought exposure:** the UI receives concise stage/tool/evidence events only, never raw model reasoning.

**Checkpointer choice:** LangGraph Postgres checkpointer (shares the app DB; no extra infra) for MVP; Redis checkpointer only if throughput later demands it.

## 7. Data & ingestion architecture

- **Structured files** (CSV/XLSX/JSON/Parquet): validated → encoding/date detection → schema inference → profiling (null %, duplicates, cardinality, type) → data-quality score → registered as a DuckDB-queryable dataset with a version.
- **DuckDB is the analytical engine** for uploaded data (fast, embedded, zero-infra, lazy/columnar). Large files processed in chunks; never fully loaded into the API process when avoidable.
- **Documents** (PDF/DOCX/TXT/MD): extract → normalize → chunk (configurable size/overlap) → embed → Qdrant (workspace-scoped collection) with versioned metadata.
- **LLM data minimization:** never send whole datasets to a provider. Send schema, metadata, small samples, or aggregated results only.

## 8. Technology stack & pinned versions

> **Compatibility note.** The host machine runs **Python 3.14.6**, but the backend targets **Python 3.12** inside Docker. Rationale: the scientific stack (SciPy, scikit-learn, statsmodels) and some LLM/runtime wheels are most reliably available and tested on 3.12 in late 2026; pinning the container removes host-version risk entirely and keeps every contributor reproducible. Host 3.14 is fine for tooling/scripts.
>
> **Pinning policy.** Versions below are **proposed, verified-compatible defaults** as of 2026-12-01. The authoritative lockfile is produced **inside the 3.12 image** via `uv lock` (or `pip-compile`) during Phase 1 setup, then committed. We do not finalize pins against the host's 3.14 interpreter.

### Backend (Python 3.12)

| Package | Proposed pin | Notes |
|---|---|---|
| fastapi | ^0.11x (latest stable) | ASGI app; verify at lock time |
| uvicorn[standard] | latest stable | server |
| pydantic | ^2.x | v2 required by LangChain v1 and FastAPI |
| pydantic-settings | ^2.x | env config |
| langchain | **1.4.x** | v1 line; `langchain-core` ~1.6.x |
| langchain-core | **1.6.x** | pulled by langchain |
| langgraph | **1.2.x** | modern graph/agent API; **no** legacy `AgentExecutor`/`initialize_agent` |
| langgraph-checkpoint-postgres | latest for lg 1.2 | checkpointing |
| langsmith | **0.14.x** | optional tracing; off by default |
| langchain-google-genai | latest compatible | Gemini provider |
| langchain-openai | latest compatible | OpenAI provider |
| langchain-anthropic | latest compatible | Anthropic provider |
| sqlalchemy | ^2.x | ORM |
| alembic | latest stable | migrations |
| psycopg[binary] | ^3.x | Postgres driver (psycopg3) |
| duckdb | latest stable | analytical engine |
| sqlglot | latest stable | SQL AST validation |
| pandas | ^2.x | dataframes |
| numpy | ^2.x | verify sklearn/scipy numpy-2 compatibility at lock |
| scipy | latest stable | stats |
| scikit-learn | latest stable | ML |
| statsmodels | latest stable | stats/forecasting |
| qdrant-client | latest stable | vectors |
| redis | latest stable | cache/jobs (optional) |
| pypdf / python-docx / openpyxl | latest stable | document & xlsx parsing |
| pyarrow | latest stable | Parquet |
| python-jose[cryptography] / passlib[bcrypt] or argon2-cffi | latest stable | JWT + password hashing |
| slowapi | latest stable | rate limiting |
| pytest / pytest-asyncio / httpx | latest stable | tests |
| ruff / mypy | latest stable | lint + type check |

> **Why LangChain v1 / LangGraph 1.x:** the v1 release line made LangGraph the supported agent-orchestration path and deprecated the old chain/agent constructors. Building on v1 satisfies the "no deprecated APIs" requirement. `create_react_agent` (langgraph prebuilt) and explicit `StateGraph` are the sanctioned patterns.

### Frontend (Node)

| Package | Proposed pin | Notes |
|---|---|---|
| next | latest stable (App Router) | React framework |
| react / react-dom | matched to Next | |
| typescript | ^5.x | |
| tailwindcss | ^4.x (or latest stable) | styling |
| shadcn/ui | current | component layer over Radix |
| @tanstack/react-query | ^5.x | server state |
| plotly.js / react-plotly.js | latest stable | interactive charts |
| zod | ^3/4.x | client-side spec validation |
| vitest + @testing-library/react | latest stable | component tests |
| @playwright/test | latest stable | e2e |

### Infrastructure (Docker images, pinned by digest in Phase 5)

PostgreSQL 16/17, Qdrant latest stable, Redis 7 (optional), Python 3.12-slim, Node LTS.

**Model/provider note:** model IDs and prices move monthly. We **do not hardcode** model names — they are env vars (see §9 and `.env.example`), and the cost table in [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) is a dated snapshot to re-verify against official pricing pages before locking.

## 9. LLM provider abstraction

```mermaid
graph LR
  CALL[Agent needs chat/embedding] --> PROV[Provider interface]
  PROV --> G[GeminiProvider]
  PROV --> O[OpenAIProvider]
  PROV --> A[AnthropicProvider]
  PROV --> CAP[capabilities check<br/>structured output / tools]
  PROV --> RETRY[timeout + backoff w/ jitter + rate-limit handling]
  PROV --> ACCT[token accounting + cost estimate]
```

- Configured purely via env: `LLM_PROVIDER`, `LLM_MODEL`, `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, optional `FALLBACK_PROVIDER`.
- Uniform surface: `chat(structured_output=…, tools=…)`, `embed(...)`, capability introspection, cost/token metering.
- **Never silently fail over to a paid provider.** Fallback is explicit config only.
- Default dev provider: **Gemini** (cheapest + generous free tier for low-volume dev).

## 10. Observability

- **Local structured logging always on:** correlation IDs, run ids, node timings, tool I/O (redacted), token/cost, retries, errors, validation outcomes. The system is fully usable with no LangSmith account.
- **LangSmith optional & redacted:** enabled only by env; tracing disabled automatically when sensitive data can't be shared. Never logs secrets or full datasets.

## 11. Project structure

```
datamind-ai/
  apps/
    web/                      # Next.js
    api/
      app/
        agents/               # supervisor, sql, python, rag, ml, viz, report, validation
        graph/                # state, nodes, edges, checkpointing, budgets
        tools/                # typed LangChain tools (deterministic compute)
        providers/            # gemini/openai/anthropic abstraction
        retrieval/            # chunking, embeddings, qdrant, rerank
        ingestion/            # file validation, profiling, duckdb registration
        services/             # auth, workspace, dataset, run, report services
        models/               # SQLAlchemy models
        schemas/              # Pydantic request/response + structured outputs
        security/             # sql guard, sandbox client, redaction, authz
        evaluation/           # benchmark runners, metrics
      tests/
  infrastructure/             # Dockerfiles, compose, qdrant/pg config
  benchmarks/                 # datasets + expected answers
  sample_data/                # demo datasets + doc KB
  scripts/                    # dev/setup/seed scripts
  docs/
  .github/workflows/          # CI
```

## 12. Key architectural decisions (ADRs, condensed)

| Decision | Choice | Trade-off accepted |
|---|---|---|
| Orchestration | LangGraph explicit `StateGraph` over ad-hoc chains | More upfront wiring; gain bounded, checkpointable, testable control flow |
| Numeric trust | Deterministic validation gate | Extra engineering; eliminates hallucinated numbers |
| Analytical engine | DuckDB for uploaded data | Another engine to learn; gain speed + zero infra + SQL on files |
| Python analysis | Typed tools first, sandbox for arbitrary code | Less "flexible" than free codegen; vastly safer and testable |
| Checkpointer | Postgres (shared) for MVP | Slightly more DB load; avoids extra infra |
| Backend Python | 3.12 in Docker despite 3.14 host | Can't use host interpreter directly; full reproducibility & wheel availability |
| Provider default | Gemini | Vendor-specific quirks; lowest dev cost |
| Charts | Validated JSON specs, client renders | No arbitrary frontend code from LLM; safe + consistent |

## 13. Open questions for approval

1. **Auth:** email/password + JWT sessions for MVP, or add OAuth later? (Proposal: password+JWT now.)
2. **Reranking:** include a cross-encoder reranker in Phase 3, or defer? (Proposal: optional, config-gated.)
3. **Redis:** introduce only when background jobs/caching are justified (Proposal: defer to Phase 3+).
4. **License:** MIT vs Apache-2.0 (Proposal: Apache-2.0 for the patent grant).
