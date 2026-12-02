# DataMind AI — Database Schema Proposal

**Status:** Phase 0 proposal · **Last updated:** 2026-12-01 · Engine: **PostgreSQL** (app metadata). Managed by SQLAlchemy 2 + Alembic migrations.

Uploaded tabular *data* is **not** stored as app tables — it lives in the object store and is queried via **DuckDB**. PostgreSQL holds only metadata, orchestration records, and audit data.

## Conventions

- Primary keys: `uuid` (`gen_random_uuid()`), column `id`.
- Every table: `created_at timestamptz not null default now()`, and mutable tables also `updated_at timestamptz` (trigger-maintained).
- Tenancy: almost everything carries `workspace_id` and is filtered by it on every query. FKs `on delete` chosen per relationship (cascade for owned children, restrict for referenced lookups).
- Soft vs hard delete: user-facing resources use `deleted_at` (soft) + a background hard-delete job for retention compliance; audit logs are append-only and never updated.
- No secrets in plaintext: DB connection passwords and provider keys are stored only as references to a secrets manager / encrypted with envelope encryption — never as readable columns.

## Entity-relationship overview

```mermaid
erDiagram
  users ||--o{ workspace_members : has
  workspaces ||--o{ workspace_members : has
  workspaces ||--o{ data_sources : contains
  workspaces ||--o{ datasets : contains
  workspaces ||--o{ documents : contains
  workspaces ||--o{ db_connections : contains
  workspaces ||--o{ chat_sessions : contains
  data_sources ||--o{ datasets : produces
  datasets ||--o{ dataset_versions : versioned_by
  db_connections ||--o{ data_sources : backs
  chat_sessions ||--o{ messages : contains
  chat_sessions ||--o{ agent_runs : triggers
  agent_runs ||--o{ agent_steps : has
  agent_steps ||--o{ tool_executions : has
  agent_runs ||--o{ analysis_artifacts : produces
  agent_runs ||--o{ reports : produces
  agent_runs ||--o{ usage_records : meters
  workspaces ||--o{ evaluation_datasets : owns
  evaluation_datasets ||--o{ evaluation_results : scored_by
  users ||--o{ audit_logs : acts
```

## Tables

### Identity & tenancy

**users** — `id`, `email` (unique, citext), `password_hash`, `full_name`, `is_active`, `last_login_at`, timestamps. Password hashed with Argon2id (or bcrypt). No plaintext.

**workspaces** — `id`, `owner_id → users`, `name`, `slug` (unique), `settings jsonb`, `deleted_at`, timestamps.

**workspace_members** — `id`, `workspace_id → workspaces`, `user_id → users`, `role` (`owner|admin|analyst|viewer`), timestamps. Unique(`workspace_id`,`user_id`). This is the authorization backbone.

### Data sources

**data_sources** — `id`, `workspace_id`, `type` (`file|database`), `name`, `status`, `metadata jsonb`, `deleted_at`, timestamps. Logical parent of a dataset or external DB.

**db_connections** — `id`, `workspace_id`, `name`, `engine` (`postgresql`), `host`, `port`, `database`, `username`, `secret_ref` (pointer to secrets store — **never the password**), `ssl_mode`, `allowed_schemas text[]`, `is_read_only bool default true`, `last_verified_at`, `deleted_at`, timestamps. External DB access is opt-in and read-only.

**datasets** — `id`, `workspace_id`, `data_source_id`, `name`, `format` (`csv|xlsx|json|parquet`), `current_version_id`, `row_count`, `column_count`, `data_quality_score numeric`, `deleted_at`, timestamps.

**dataset_versions** — `id`, `dataset_id`, `version int`, `storage_uri` (object store key), `schema jsonb` (inferred types), `profile jsonb` (null %, duplicates, cardinality, distributions), `checksum`, `size_bytes`, `created_by → users`, `created_at`. Unique(`dataset_id`,`version`).

**documents** — `id`, `workspace_id`, `name`, `format` (`pdf|docx|txt|md`), `storage_uri`, `version int`, `status` (`pending|ingesting|ready|failed`), `chunk_count`, `qdrant_collection`, `metadata jsonb`, `deleted_at`, timestamps. Vectors live in Qdrant keyed by `(workspace_id, document_id, version, chunk_id)`.

### Conversation & orchestration

**chat_sessions** — `id`, `workspace_id`, `user_id`, `title`, `dataset_ids uuid[]`, `deleted_at`, timestamps.

**messages** — `id`, `session_id`, `role` (`user|assistant|system`), `content text`, `citations jsonb`, `viz_specs jsonb`, `run_id → agent_runs` (nullable), `created_at`. Append-only per session.

**agent_runs** — `id`, `session_id`, `workspace_id`, `user_id`, `question text`, `status` (`queued|running|succeeded|failed|cancelled`), `intent`, `plan jsonb`, `selected_agents text[]`, `final_answer text`, `citations jsonb`, `error_class`, `tokens_total int`, `estimated_cost_usd numeric`, `graph_steps int`, `elapsed_ms int`, `idempotency_key` (unique, nullable), `started_at`, `finished_at`, `created_at`. The run header; mirrors the LangGraph typed state.

**agent_steps** — `id`, `run_id`, `seq int`, `node` (graph node name), `agent`, `status`, `input_summary jsonb`, `output_summary jsonb` (redacted), `retry_count int`, `tokens int`, `elapsed_ms int`, `created_at`. Unique(`run_id`,`seq`). Powers the execution monitor.

**tool_executions** — `id`, `step_id`, `tool_name`, `arguments jsonb` (redacted), `result_ref` (pointer to artifact / inline small result), `status`, `error text`, `elapsed_ms int`, `created_at`. The authoritative record validation checks numbers against.

**analysis_artifacts** — `id`, `run_id`, `workspace_id`, `type` (`table|chart_spec|model_metrics|stat_result`), `storage_uri`/`payload jsonb`, `schema jsonb`, `created_at`. Result tables, chart specs, ML metrics.

**reports** — `id`, `run_id`, `workspace_id`, `title`, `summary text`, `body_markdown text`, `pdf_uri`, `status`, `created_by → users`, timestamps.

### Evaluation, usage, audit

**evaluation_datasets** — `id`, `workspace_id` (nullable for shared benchmarks), `name`, `category` (`sql|rag|agent|numeric|ml|system`), `cases jsonb` (question + verified expected answer + tolerance), `version int`, timestamps.

**evaluation_results** — `id`, `evaluation_dataset_id`, `run_label`, `commit_sha`, `metrics jsonb` (per-category metrics from executed runs), `passed int`, `failed int`, `created_at`. Metrics only ever written from real benchmark executions.

**usage_records** — `id`, `workspace_id`, `run_id`, `provider`, `model`, `input_tokens`, `output_tokens`, `embedding_tokens`, `estimated_cost_usd numeric`, `created_at`. Feeds the analytics dashboard cost/latency panels.

**audit_logs** — `id`, `workspace_id` (nullable), `actor_user_id`, `action`, `resource_type`, `resource_id`, `ip`, `correlation_id`, `metadata jsonb`, `created_at`. **Append-only**; records sensitive actions (login, external DB connect, data deletion, settings changes). Never records secrets.

## Indexing plan (initial)

- `workspace_members(workspace_id, user_id)` unique; `(user_id)` for "my workspaces".
- Every tenant table: index on `workspace_id`; composite `(workspace_id, created_at desc)` for listings/pagination.
- `messages(session_id, created_at)`; `agent_runs(session_id, created_at desc)`; `agent_runs(status)` for active-run queries.
- `agent_steps(run_id, seq)`; `tool_executions(step_id)`.
- `usage_records(workspace_id, created_at)` for dashboard aggregates.
- `audit_logs(workspace_id, created_at)`, `audit_logs(actor_user_id, created_at)`.
- `users(email)` unique (citext).

## Retention & secure deletion

- Soft-delete (`deleted_at`) on user resources; a scheduled job hard-deletes after the retention window and purges object-store blobs + Qdrant vectors for the same keys.
- `DELETE workspace` cascades to owned children in a transaction, enqueues blob/vector purge, and writes an audit entry.
- Audit logs retained per policy and excluded from user-triggered deletion.

## Migrations

Alembic from day one; autogenerate reviewed by hand (never blindly applied). Each migration is reversible where feasible; destructive migrations require explicit review. No `create_all` in production paths.
