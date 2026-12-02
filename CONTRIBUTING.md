# Contributing to DataMind AI

## Principles
- **Never fabricate numbers or results.** Every figure must trace to a tool output.
- **Deterministic logic for deterministic tasks** — add an LLM call only when reasoning is genuinely needed.
- **Nothing is "done" without evidence** — passing tests or a working command.

## Backend (Python 3.12)
```bash
cd apps/api
python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements-dev.txt
ruff format .          # format
ruff check .           # lint
pytest                 # tests (LLM mocked, no API cost)
```
- Add new analysis/ML capabilities as **typed tools** (`app/tools/`), not arbitrary codegen.
- Changing models? Add an Alembic migration (`alembic revision -m "..."`) and verify `upgrade`/`downgrade`.
- Keep live-provider/eval tests opt-in so CI never spends API credits.

## Frontend (Node LTS)
```bash
cd apps/web
npm install
npm run typecheck
npm run build
```

## Pull requests
- CI (format, lint, type check, tests, build, offline evaluation) must pass.
- Update `IMPLEMENTATION_STATUS.md` and `CHANGELOG.md` for user-visible changes.
- Don't commit secrets (`.env`, keys). Don't provision paid infra or deploy publicly without approval.
