# DataMind AI — Security Threat Model & Controls

**Status:** Phase 0 proposal · **Last updated:** 2026-12-01

Security is designed in from Phase 1, not bolted on. The guiding assumption: **all external data and all model output is untrusted.** This includes uploaded files, DB contents, retrieved documents, and the LLM's own responses.

## 1. Trust boundaries

```mermaid
graph TB
  subgraph Untrusted
    USER[User input / uploads]
    DOCS[Retrieved documents]
    EXTDB[External user databases]
    MODELOUT[LLM output]
  end
  subgraph Trusted-controlled
    API[FastAPI + authz]
    ORCH[LangGraph orchestrator]
    GUARD[SQL guard / validators]
  end
  subgraph Isolated
    SBX[Python sandbox - no net, no secrets]
  end
  USER --> API
  DOCS --> ORCH
  EXTDB --> GUARD
  MODELOUT --> GUARD
  API --> ORCH
  ORCH --> GUARD
  ORCH --> SBX
```

Secrets (provider API keys, DB passwords, JWT signing keys) live **only** in the trusted control plane and the secrets store. They are never placed into agent context, prompts, tool arguments, logs, traces, or error messages.

## 2. Threat model (STRIDE, abridged)

| Threat | Vector | Mitigation |
|---|---|---|
| **Spoofing** | Stolen/forged sessions | JWT with short-lived access + rotating refresh; Argon2id password hashing; rate-limited auth; secure/httpOnly cookies |
| **Tampering** | Malicious SQL / destructive statements | SQLGlot AST validation, SELECT-only, single-statement, DDL/DML block, schema allowlist, read-only credentials |
| **Tampering** | Prompt injection via documents/data | Retrieved text is data, never instructions; structured prompts with explicit role separation; injection heuristics; no tool invocation decided by document content alone |
| **Repudiation** | Disputed sensitive actions | Append-only audit log (login, external-DB connect, deletions, settings) with correlation IDs; audit cannot be disabled by agents |
| **Information disclosure** | Cross-workspace data leakage | `workspace_id` enforced on every query + authz check per request; Qdrant collections workspace-scoped; no shared DuckDB files across workspaces |
| **Information disclosure** | Secrets in logs/traces | Centralized redaction filter; secret refs not values in DB; LangSmith off by default and redacted when on |
| **Information disclosure** | Whole dataset sent to provider | Data minimization: only schema/metadata/samples/aggregates to LLM; enforced in providers layer |
| **Denial of service** | Huge uploads, runaway queries/loops | File-size caps, row/time limits on SQL, graph step/tool/token budgets, request rate limiting, sandbox CPU/mem/timeout |
| **Elevation of privilege** | Arbitrary code execution | Typed tools preferred; arbitrary Python only in a non-root, network-less, secret-less sandbox container with resource caps; **never** `exec` in the API process |
| **SSRF** | External DB host pointing at internal services | Host allow/deny validation, block private/link-local ranges, DNS-rebind protection, explicit opt-in + human approval, read-only enforced |
| **Path traversal** | Crafted filenames on upload | Server-generated storage keys, reject `..`/absolute paths, validate extension + magic bytes, store outside web root |

## 3. Control catalogue (what Phase 1+ must implement)

### Authentication & authorization
- Argon2id (or bcrypt) hashing; never store or log plaintext.
- JWT access tokens (short TTL) + refresh rotation; logout invalidates refresh.
- Every API endpoint authenticated; every resource access authorized against `workspace_members`.
- No cryptography invented — use vetted libraries only.

### SQL security
- Read-only DB role/credentials for all query execution.
- SQLGlot AST parse → reject non-SELECT, multiple statements, DDL/DML, unsafe functions, unauthorized schemas/tables/columns.
- Auto-inject/enforce `LIMIT`; `statement_timeout`; row-count cap.
- Executed SQL is surfaced to the user (transparency) but generated against **schema only**, never raw data.

### Prompt-injection defenses
- Retrieved/ingested content wrapped and labeled as untrusted data in prompts.
- Tool-use decisions gated by the supervisor's plan, not by instructions embedded in documents.
- Output validation catches attempts to exfiltrate or to assert unsupported claims.
- Citations required; ungrounded claims blocked by the validation gate.

### File-upload security
- Allowlist of extensions **and** content-type/magic-byte verification.
- Size limits (configurable) and streaming/chunked parsing.
- Server-generated opaque storage keys; no user-controlled paths.
- Parsing libraries run with limits; malformed files fail closed.

### Sandbox (arbitrary Python)
- Separate container: no network, no mounted secrets, restricted read-only FS, non-root user, CPU + memory + wall-clock limits, output-size cap, one-shot execution.
- The main backend never executes LLM-generated Python.

### Secrets & config
- Secrets via environment / secrets manager; `.env` git-ignored; `.env.example` documents keys without values.
- Envelope encryption or secret-store references for DB passwords and provider keys.
- Redaction filter on all logs/traces/errors.

### Network & transport
- CORS restricted to known frontends.
- Rate limiting per IP/user/endpoint.
- TLS in production; security headers.

### Observability without leakage
- Structured local logs with correlation IDs; tool I/O redacted.
- LangSmith opt-in, redacted, auto-disabled when sensitive data can't be shared.

## 4. Abuse/adversarial testing (Phase 4)

- Prompt-injection corpus (documents that try to issue instructions / exfiltrate).
- SQL-injection and destructive-statement attempts (must be rejected and audited).
- Path-traversal and malicious-file uploads.
- SSRF probes against DB connection setup.
- Cross-workspace access attempts (must fail authz).
- Resource-exhaustion inputs (oversized files, pathological queries, loop-inducing questions).

All of these become automated security tests; results are reported from real runs, never asserted.

## 5. Non-goals / explicit prohibitions

- No arbitrary shell command execution, ever.
- No agent access to environment secrets.
- No disabling of audit logging by application logic.
- No silent fail-over to a paid provider.
- No public deployment or paid-infra provisioning without explicit owner approval.

## 6. Responsible disclosure

A `SECURITY.md` contact + disclosure process will be finalized before any public release. Until then this document is the internal control reference.
