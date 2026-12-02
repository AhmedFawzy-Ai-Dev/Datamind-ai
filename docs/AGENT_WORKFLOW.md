# DataMind AI — Agent Workflow

A run is a bounded LangGraph `StateGraph`. The supervisor classifies a
**capability** and routes to the minimal specialist; deterministic nodes do the
rest. A run never reaches a final answer without passing the numeric-validation
gate.

```mermaid
graph TD
  START((question)) --> IV[input_validation]
  IV --> IC[classify_intent -- supervisor LLM]
  IC -->|data_query| SQL[sql_agent]
  IC -->|statistics| PY[python_agent]
  IC -->|prediction| ML[ml_agent]
  IC -->|document| RAG[rag_agent]
  IC -->|clarify / unsupported| FIN[finalize]
  SQL --> VIZ[build_viz]
  PY --> VIZ
  ML --> VIZ
  RAG --> VIZ
  VIZ --> DA[draft_answer -- LLM]
  DA --> VAL[validate -- deterministic]
  VAL -->|grounded| FIN
  VAL -->|ungrounded & retries left| DA
  VAL -->|retries exhausted| FIN
  FIN --> END((grounded answer))
```

## Nodes

| Node | Kind | Role |
|---|---|---|
| input_validation | deterministic | reject empty question / missing dataset |
| classify_intent | LLM | choose capability; may ask for clarification |
| sql_agent | LLM + tools | NL→SQL, AST-validated, read-only, bounded repair |
| python_agent | LLM-pick + deterministic | one typed stats tool runs the computation |
| ml_agent | LLM-pick + deterministic | one typed ML task (leak-safe, naive baseline) |
| rag_agent | deterministic | retrieve + cite; retrieved text framed as untrusted |
| build_viz | deterministic | validated chart spec from the results (if any) |
| draft_answer | LLM | write the answer from the evidence only |
| validate | deterministic | **every number must trace to a tool output** |
| finalize | deterministic | assemble answer, status, citations, provenance |

## Guarantees

- **Grounding:** `validate` grounds the answer's numbers against the exact figures
  the tools produced (cells + derived aggregates for SQL; declared metrics for
  stats/ML; numbers present in retrieved chunks for RAG). Ungrounded → bounded
  retry, then an honest "couldn't ground" fallback with the raw evidence.
- **Bounded:** max graph steps, max tool calls, token/cost budget, wall-clock
  timeout, and a capped validate→draft retry loop.
- **Fewer LLM calls:** routing, visualization, validation, retrieval, and
  finalize are plain functions — the model is used only where reasoning is needed.
- **Checkpointed:** a checkpointer persists state per `thread_id` for recovery.
