# DataMind AI — API (backend)

Phase 1 Core AI MVP: upload a CSV → ask a question → the supervisor plans and
routes → the SQL agent generates AST-validated, read-only SQL → DuckDB executes
it → a **deterministic validation gate** cross-checks every number in the answer
against the real results → a grounded answer is returned. Numbers are never
invented.

## Run the tests (canonical: Python 3.12 in Docker)

```bash
# from apps/api
docker build -f Dockerfile --target test -t datamind-api-test .
docker run --rm datamind-api-test            # runs pytest
```

## Run the API locally

```bash
# Python 3.12 recommended (see note below)
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements.txt
cp ../../.env.example .env                          # set LLM_MODEL + GOOGLE_API_KEY to use Gemini
uvicorn app.main:app --reload --port 8000
# OpenAPI docs: http://localhost:8000/docs
```

For offline/dev without an API key, set `LLM_PROVIDER=mock` (deterministic stub).

## Key endpoints (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| POST | `/datasets` | upload a CSV → schema, profile, quality score, preview |
| GET | `/datasets/{id}` | dataset metadata |
| POST | `/chat` | ask a question → grounded answer + SQL + results + validation |
| POST | `/chat/stream` | same, streamed as Server-Sent Events (real per-node progress) |

## Layout

`app/providers` (LLM abstraction) · `app/ingestion` (CSV + profiling) ·
`app/services` (DuckDB dataset registry, run orchestration) ·
`app/security` (SQL guard, numeric validation, redaction) ·
`app/agents` (supervisor, SQL agent) · `app/graph` (LangGraph state/nodes/builder) ·
`app/api` (routes). Tests in `tests/`.

## Python version note

The backend targets **Python 3.12** (see repo `docs/ARCHITECTURE.md`). The Docker
image is the source of truth. The suite also runs on newer hosts when wheels are
available; LangSmith currently emits a harmless `asyncio.iscoroutinefunction`
deprecation warning on 3.14 only.
