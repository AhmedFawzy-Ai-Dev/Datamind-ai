# DataMind AI

> An autonomous, multi-agent AI data analyst. Upload data or connect a database, ask questions in plain language, and get **grounded, validated** answers — with SQL, statistics, forecasts, charts, citations, and reports. Never fabricated numbers.

**Status:** Phases 0–4 complete, Phase 5 (production prep) in progress — backend **86 tests green**, 3 migrations, frontend builds clean, offline evaluation suite passing. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

---

## Problem statement

Business data lives in CSVs, spreadsheets, databases, and documents. Getting an answer usually means a human who can write SQL, run pandas, pick a chart, and read the fine print in a policy PDF. Generic "chat with your data" tools paper over this with a single LLM call that hallucinates numbers, invents columns, and gives no evidence.

DataMind AI treats analytics as an **engineering problem, not a prompting problem**: a bounded, observable multi-agent workflow where an LLM *plans and explains*, deterministic tools *compute*, and a validation layer *checks every numeric claim against real tool output before it reaches the user*.

## What makes it different

- **Deterministic compute, LLM orchestration.** Numbers come from SQL/pandas/scikit-learn, not from the model. The model routes, explains, and summarizes.
- **A validation gate that can't be skipped.** Every numeric claim in the final answer is cross-checked against recorded tool outputs. An LLM judge is *never* the sole arbiter of numeric correctness.
- **Secure by construction.** Read-only DB credentials, AST-validated SQL, sandboxed Python, workspace isolation, prompt-injection defenses, no secret access from agents.
- **Observable.** Real backend execution events stream to the UI; LangSmith tracing is optional, redacted, and off by default.
- **Reproducible evaluation.** A benchmark suite with verified expected answers; all reported metrics come from executed runs.

## Core features

| Area | Capability |
|---|---|
| Ingestion | CSV, XLSX, JSON, Parquet, PDF, DOCX, TXT, Markdown; schema inference, profiling, data-quality scoring, versioning |
| SQL analytics | NL→SQL with AST validation, read-only execution, bounded repair, query explanation (PostgreSQL + DuckDB) |
| Statistical analysis | EDA, descriptive stats, correlation, distribution, outliers, hypothesis tests (typed tools, not arbitrary codegen) |
| Machine learning | Regression, classification, clustering, anomaly detection, forecasting — with leak-safe splits and naive baselines |
| RAG | Document ingest → Qdrant → semantic/hybrid retrieval with citations; retrieved text treated as untrusted data |
| Visualization | Validated JSON chart specs (bar/line/scatter/histogram/box/heatmap/pie), rendered interactively on the client |
| Reporting | Executive summaries, findings, evidence, limitations; exportable to PDF/Markdown |
| Validation | Deterministic numeric cross-checks, citation checks, chart-data consistency, bounded reflection loops |

## Technology stack

**Backend/AI:** Python 3.12, FastAPI, LangChain v1, LangGraph v1, LangSmith (optional), Pydantic v2, SQLAlchemy 2 + Alembic, Pandas, NumPy, SciPy, scikit-learn, statsmodels, DuckDB, SQLGlot, Pytest.
**Frontend:** Next.js (App Router) + TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, Plotly.js, SSE streaming.
**Infra:** PostgreSQL, Qdrant, Redis (when justified), Docker + Compose, GitHub Actions. S3-compatible storage abstraction for production; local filesystem in dev.

Exact pinned versions and the compatibility assessment live in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#8-technology-stack--pinned-versions).

## Documentation map

| Doc | Purpose |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System & agent architecture, LangGraph design, tech stack |
| [docs/AGENT_WORKFLOW.md](docs/AGENT_WORKFLOW.md) | The run graph, nodes, and grounding guarantees |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | PostgreSQL schema + ER diagram |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model and security controls |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Benchmark suite, metrics, how to run, latest results |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker Compose, non-Docker, production plan |
| [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) | Phased roadmap, MVP criteria, resource & cost estimates |
| [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) | What's built, what's not, known issues |
| [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) | History & contribution guide |

## Quickstart

```bash
cp .env.example .env            # optional — runs in mock mode without keys
docker compose up --build       # postgres, qdrant, api, web
# web http://localhost:3000   ·   API docs http://localhost:8000/docs
```

For real analysis, set `LLM_PROVIDER=google`, `LLM_MODEL`, `GOOGLE_API_KEY`,
`EMBEDDING_PROVIDER=google` in `.env`. Backend/frontend dev without Docker:
see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Demo workflow

1. Register → create a workspace.
2. Upload [sample_data/retail_sales.csv](sample_data/retail_sales.csv) and (for RAG) [sample_data/business_policies.md](sample_data/business_policies.md).
3. Start an analysis and ask questions from [sample_data/demo_questions.md](sample_data/demo_questions.md) — answers there are DuckDB-verified ground truth.

## Evaluation results (offline, deterministic — from executed runs)

| Category | Metric | Value |
|---|---|---|
| SQL safety | accept/reject accuracy · unauthorized rejection | 1.0 · 1.0 |
| Numeric | tolerance match accuracy | 1.0 |
| Retrieval | recall@2 · MRR | 0.95 · 1.0 |

58 benchmark cases; reproduce with `python scripts/run_eval.py`. Live-LLM agent
metrics are opt-in (require a provider key).

## Known limitations

- Model IDs/prices are a dated snapshot — re-verify against official provider pages before locking config.
- Tests/eval ran on the host (Python 3.14 / SQLite); the **Python 3.12 Docker image and a live Postgres/Qdrant run are not yet verified** (Docker daemon was offline during development).
- The frontend covers auth/datasets/chat; **documents & reports UI** are backend-complete but not yet surfaced in the web app.
- Live-provider agent evaluation and load/latency (P50/P95) benchmarking are pending.

## Future improvements

External database connectors (read-only, SSRF-gated), reranking in RAG, a
Postgres-backed checkpointer, documents/reports/evaluation UI pages, and
load-test benchmarking.

## License

To be selected before first public release (MIT or Apache-2.0 recommended). Demo datasets will be synthetic or carry documented public licenses.
