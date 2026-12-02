# Changelog

All notable changes to DataMind AI. Dates are absolute.

## [Unreleased]

### Live LLM verification (real Gemini) (2026-12-01)
- Verified grounded answers end to end with real Gemini: SQL (numbers match ground truth), statistics (Python agent), RAG (document agent, cited), and report + PDF export.
- Added `langchain-google-genai` (own Docker layer); embedder now probes its true dimension and defaults to `models/gemini-embedding-001` (text-embedding-004 retired); provider errors degrade gracefully (no 500) on chat and SSE.

### Live stack verification & deploy fixes (2026-12-01)
- Verified the full Docker stack end to end: 4 healthy services, Postgres migrations 0001→0003, live Qdrant RAG round-trip, API flow (auth/datasets/documents/sessions/chat/eval), 86 tests on the 3.12 image.
- Fixed: web image missing `public/`; `/data/storage` volume permission for the non-root API user; Qdrant point-ID format (deterministic `uuid5`).

### Phase 5 — Production preparation (2026-12-01)
- `docker-compose.yml` (Postgres, Qdrant, API, web) with health checks and volumes.
- API Docker entrypoint runs Alembic migrations on start; web ships a Next.js standalone image.
- GitHub Actions CI: ruff lint + format check, mypy (advisory), pytest, migration up/down, frontend typecheck + build, offline evaluation artifact, dependency audits (advisory).
- Demo knowledge base (`business_policies.md`) and demo questions with DuckDB-verified answers.
- Docs: `DEPLOYMENT.md`, `AGENT_WORKFLOW.md`, `CONTRIBUTING.md`, this changelog; README refresh.
- Repo-wide `ruff format` normalization.

### Phase 4 — Evaluation & security (2026-12-01)
- 58-case benchmark suite; deterministic evaluation framework (SQL safety, numeric tolerance, RAG recall@k/precision@k/MRR) with runner, CLI, and an auth'd API endpoint.
- SSRF guard; security test suite (SSRF, path traversal, SQL injection, upload limits, fabrication blocking, workspace isolation).

### Phase 3 — Advanced AI (2026-12-01)
- Typed Python statistical tools and an ML agent (leak-safe splits, naive baselines).
- Validated visualization specs; unified evidence→validation across all agents; capability routing; checkpointing.
- RAG: document ingestion (TXT/MD/PDF/DOCX), chunking, pluggable embeddings (mock + Google/OpenAI) and vector store (in-memory + Qdrant), workspace-isolated retrieval with citations, injection-safe framing.
- Report agent: executive reports (fact/stat/prediction/document/recommendation) with provenance, grounding-gated narrative, Markdown + PDF export.

### Phase 2 — Application foundation (2026-12-01)
- PostgreSQL/SQLAlchemy models + Alembic; Argon2 + JWT auth; workspaces with membership authorization and isolation; persistent datasets/sessions/messages/runs.
- Next.js (App Router) frontend: auth, dashboard, workspace, dataset profiling, streaming chat with charts and a validation badge.

### Phase 1 — Core AI MVP (2026-12-01)
- FastAPI backend; LLM provider abstraction (Gemini + mock); CSV ingestion + profiling; DuckDB; SQLGlot-guarded SQL agent; LangGraph supervisor; deterministic numeric-validation gate; chat API + SSE.

### Phase 0 — Architecture & planning (2026-12-01)
- Architecture, agent/graph design, database schema, security threat model, roadmap, resource & cost estimates, MVP acceptance criteria.
