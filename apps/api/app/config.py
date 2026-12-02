"""Application configuration via environment variables (pydantic-settings).

No secrets are hardcoded. Defaults are safe for local development and let the
API boot without provider keys; a real provider is only instantiated when a run
actually executes.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # Core
    environment: str = "development"
    log_level: str = "info"
    cors_allowed_origins: str = "http://localhost:3000"

    # Persistence (default sqlite for zero-config dev; set a Postgres URL in prod)
    database_url: str = "sqlite:///./datamind_dev.db"
    db_echo: bool = False

    # Auth
    jwt_secret_key: str = "dev-insecure-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7
    password_hash_scheme: str = "argon2"

    # Storage
    storage_backend: str = "local"
    local_storage_dir: str = "./storage"

    # LLM provider (models are configurable, never hardcoded)
    llm_provider: str = "google"  # google | openai | anthropic | mock
    llm_model: str = ""  # set a current model id in .env
    fallback_provider: str = ""  # explicit only; no silent paid fallback
    llm_request_timeout_seconds: int = 60
    llm_max_retries: int = 4

    google_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    embedding_provider: str = "google"  # google | openai | mock
    embedding_model: str = ""

    # Retrieval (RAG)
    chunk_size: int = 800
    chunk_overlap: int = 150
    rag_top_k: int = 4
    qdrant_url: str = ""  # empty -> in-memory vector store (dev)
    qdrant_api_key: str = ""

    # Execution budgets (bounded orchestration)
    max_graph_steps: int = 24
    max_tool_calls: int = 16
    max_tokens_per_run: int = 120_000
    max_retries_per_node: int = 2
    run_wallclock_timeout_seconds: int = 120
    per_run_cost_budget_usd: float = 0.50

    # SQL safety
    sql_statement_timeout_ms: int = 10_000
    sql_max_rows: int = 10_000

    # Uploads
    max_upload_size_mb: int = 50
    allowed_upload_extensions: str = "csv,xlsx,json,parquet,pdf,docx,txt,md"

    # Observability
    langsmith_tracing: bool = False
    langsmith_project: str = "datamind-ai"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def allowed_extensions(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_upload_extensions.split(",") if e.strip()}


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
