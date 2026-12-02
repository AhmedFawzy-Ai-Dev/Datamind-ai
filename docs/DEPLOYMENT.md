# DataMind AI — Deployment

## Local (Docker Compose)

Brings up PostgreSQL, Qdrant, the API, and the web app.

```bash
cp .env.example .env            # optional; set real LLM keys for real analysis
docker compose up --build
# web: http://localhost:3000   API docs: http://localhost:8000/docs
```

- The API applies Alembic migrations on start (when `DATABASE_URL` is Postgres).
- With no keys, the API runs with `LLM_PROVIDER=mock` / `EMBEDDING_PROVIDER=mock`
  so the stack boots and the UI works end to end deterministically. For real
  analysis set in `.env`:

```env
LLM_PROVIDER=google
LLM_MODEL=<a current Gemini model id>     # verify against official docs
GOOGLE_API_KEY=...
EMBEDDING_PROVIDER=google
```

Volumes persist Postgres data, Qdrant vectors, and uploaded files.

## Local (without Docker)

**Backend** (Python 3.12):
```bash
cd apps/api
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                       # SQLite dev DB auto-creates
```
**Frontend** (Node LTS):
```bash
cd apps/web && npm install && npm run dev
```

## Production notes & plan

- **Secrets:** never commit `.env`. Set `JWT_SECRET_KEY` (≥32 bytes) and provider
  keys via the platform's secret manager. Rotate regularly.
- **Database:** managed Postgres; run `alembic upgrade head` on deploy (the API
  entrypoint does this automatically).
- **Vectors:** set `QDRANT_URL`/`QDRANT_API_KEY` for a managed/self-hosted Qdrant
  (the in-memory store is dev-only and not durable).
- **Checkpointing:** swap the LangGraph `MemorySaver` for
  `langgraph-checkpoint-postgres` for durable cross-process run recovery.
- **Storage:** switch `STORAGE_BACKEND=s3` and provide S3 settings for object
  storage (the `Storage` interface already abstracts this).
- **Scaling:** run the API under a process manager (e.g. `uvicorn`/`gunicorn`
  workers) behind a reverse proxy with TLS; set `CORS_ALLOWED_ORIGINS` to the
  real frontend origin; front the web app with the Next.js standalone server.
- **Observability:** enable LangSmith via env only where data sharing is
  acceptable; otherwise rely on local structured logs.

> Do not provision paid infrastructure or deploy publicly without explicit
> owner approval.

## Verification status

The Compose stack, the API/web Dockerfiles, and the migration-on-start entrypoint
are written and internally consistent, but a full `docker compose up` has **not**
been executed in the development environment (the Docker daemon was offline).
Backend tests, the frontend build, and the migration chain are verified
(see `IMPLEMENTATION_STATUS.md`). Running the stack is the recommended first
production-readiness check.
