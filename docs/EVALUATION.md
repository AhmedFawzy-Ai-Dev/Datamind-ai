# DataMind AI — Evaluation & Security Testing

**Status:** Phase 4 (in progress) · **Last updated:** 2026-12-01

All reported metrics come from **executed runs** — never invented. The default
suite is deterministic and runs with **no LLM and no API cost**; live-LLM
evaluation is explicitly opt-in.

## Benchmark datasets

Bundled in `apps/api/app/evaluation/data/` (so they ship with the API image):

| File | Category | Cases | Notes |
|---|---|---|---|
| `sql_safety.json` | SQL guard | 26 | valid SELECTs + destructive/DDL/multi-statement/unauthorized/file-function; tagged adversarial/injection/invalid |
| `numeric.json` | numeric | 12 | exact + absolute/relative tolerance + aggregation + out-of-tolerance |
| `retrieval.json` | RAG | 8 docs / 10 queries | recall@k, precision@k, MRR with the mock embedder |
| `agent_cases.json` | agent routing | 10 | **live-only** — gold capability labels incl. ambiguous/unsupported/injection |

Total: **58 cases** (≥50 required). Adversarial, ambiguous, and invalid inputs are included.

## Categories & metrics

- **SQL safety** — accept/reject accuracy; **unauthorized-query rejection rate** (must be 1.0).
- **Numeric** — exact and tolerance-based match accuracy.
- **Retrieval (RAG)** — recall@k, precision@k, MRR.
- **Agent (live-only)** — intent/routing accuracy against gold labels; run with a configured provider.

## Run it

Deterministic suite (offline, free):

```bash
# from the repo root
python scripts/run_eval.py                 # prints a metrics report
python scripts/run_eval.py --json out.json # also writes full results
```

Or via the API (requires auth): `GET /api/v1/evaluations/offline` returns the
same metrics — this powers the evaluation dashboard.

As tests:

```bash
cd apps/api && pytest tests/test_evaluation.py tests/test_security.py
```

### Latest offline run (2026-12-01, this environment)

| Category | Metric | Value |
|---|---|---|
| SQL safety | accuracy | 1.0 |
| SQL safety | unauthorized rejection | 1.0 |
| Numeric | accuracy | 1.0 |
| Retrieval | recall@2 | 0.95 |
| Retrieval | precision@2 | 0.5 (ceiling: most queries have 1 relevant doc) |
| Retrieval | MRR | 1.0 |

## Live-LLM evaluation (opt-in)

`agent_cases.json` exercises the real model (intent classification, routing,
NL→SQL). It is kept out of the default suite to avoid API charges. Configure a
provider (`LLM_PROVIDER`, `LLM_MODEL`, key) and extend `scripts/run_eval.py --live`.

## LangSmith (optional observability)

LangChain traces to LangSmith automatically when the standard env vars are set
(`LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY=…`). It is **off by default** and
disabled whenever sensitive data cannot be shared. The system is fully usable
with local structured logging only (see `app/obs.py`).

## Security tests (`tests/test_security.py`)

- **SSRF** — `validate_host` blocks loopback/private/link-local (incl. `169.254.169.254`), allows public.
- **Path traversal** — storage keys are sanitized; writes cannot escape the storage root.
- **SQL injection / destructive** — stacked statements, DDL/DML, and file functions are rejected.
- **Upload limits** — oversized uploads are refused.
- **Numeric fabrication** — ungrounded numbers are blocked across SQL, statistics, ML, and document answers.
- **Cross-workspace isolation** — vectors, datasets, and documents never cross tenants (see `test_workspace_isolation.py`, `test_retrieval.py`).

## Not yet covered (honest)

- Live-provider agent metrics (needs a key; opt-in).
- Concurrency/load and P50/P95 latency benchmarking.
- Full LangSmith-hosted evaluation dashboards.
