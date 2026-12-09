# OpenFlow Architecture

## Design Goals

1. **Decoupled Engine:** The Python execution engine runs independently of the React frontend and can be driven via REST API, CLI/scripts, schedules, or webhooks.
2. **Zero Mandatory Infrastructure:** SQLite in WAL mode provides ACID persistence, concurrent readers, and crash recovery with no external database or broker.
3. **Low Resource Footprint:** Target backend idle memory under 300 MB RSS on consumer laptops (measured via `benchmarks/measure_footprint.py`).
4. **Defense in Depth:** Localhost-only binding by default, encrypted credentials, SSRF guards, sandboxed file paths, and AST-restricted expression evaluation.

## System Components

```text
+-------------------------------------------------------------------+
|                     Frontend (apps/web)                           |
|  React 18 + TypeScript + Vite + Tailwind + React Flow + Zustand   |
|  Pages: Overview, Workflows, Studio, Executions, Integrations,    |
|  Templates, Credentials, Variables, Extensions, Settings, Docs    |
+---------------------------------+---------------------------------+
                                  | REST / JSON (localhost:8000)
+---------------------------------v---------------------------------+
|                     Backend API (apps/api)                        |
|  FastAPI + Pydantic v2 + Rate Limiter + Body Size & Auth Guards   |
+------+-------------+---------------+---------------+--------------+
       |             |               |               |
+------v------+ +----v--------+ +----v--------+ +----v-------------+
| Validation  | | Execution   | | Scheduler & | | Credential Vault |
| Layer       | | Engine      | | Webhooks    | | (Fernet + Keyring|
| (DAG check, | | (Async DAG, | | (APScheduler| |  + Log Redactor) |
|  schema v1) | |  retries,   | |  cron/intv) | +------------------+
+-------------+ |  timeouts,  | +-------------+
                |  recovery)  |
                +------+------+
                       |
       +---------------+---------------+
       |                               |
+------v------------------+  +---------v----------------------+
| Node & Integration      |  | Persistence (SQLAlchemy +      |
| Registry + Extension SDK|  | SQLite WAL + Alembic)          |
| (Built-in + local ext.) |  | Workflows, Executions, Steps,  |
+-------------------------+  | Credentials, Variables, Alerts |
                             +--------------------------------+
```

## Workflow Definition Schema (v1)

Workflows are stored and exported as human-readable JSON with explicit schema versioning:

```json
{
  "schema_version": 1,
  "name": "Website Uptime Monitor",
  "description": "Checks an endpoint and logs status",
  "tags": ["monitoring"],
  "nodes": [
    {
      "id": "trigger_1",
      "type": "trigger.manual",
      "label": "Manual Start",
      "position": { "x": 80, "y": 120 },
      "config": {}
    }
  ],
  "edges": [
    {
      "id": "e1",
      "source": "trigger_1",
      "target": "http_1",
      "source_handle": "out",
      "target_handle": "in"
    }
  ],
  "settings": {
    "timeout_seconds": 60,
    "max_retries": 0,
    "error_workflow_behavior": "stop"
  }
}
```

## Execution Guarantees & Limitations

- **At-most-once / best-effort delivery for external side effects:** OpenFlow does **not** claim exactly-once execution for arbitrary external HTTP/email/webhook calls. Nodes that support idempotency keys (e.g., HTTP Request custom headers) can be configured by users.
- **DAG Validation:** Workflows with unsupported cycles are rejected at validation time with explicit cycle path diagnostics before execution begins. Iteration is handled explicitly via the `logic.loop` node with a configurable maximum iteration cap.
- **Crash Recovery:** On startup, the engine inspects the `executions` table for records left in `running` or `queued` states from an unexpected process termination and marks them `interrupted` with diagnostic context so users can inspect or retry them safely without silently duplicating external side effects.
- **Concurrency Control:** An `asyncio.Semaphore` bounds concurrent workflow executions (`OPENFLOW_MAX_CONCURRENT_EXECUTIONS`).
- **Expression Safety:** Expressions inside `{{ ... }}` are parsed via Python's `ast` module and restricted to safe literals, variable lookups, indexing, boolean/comparison operators, arithmetic, and a small allowlist of pure functions (`len`, `lower`, `upper`, `trim`, `round`, `str`, `int`, `float`, `bool`, `default`, `join`, `split`). Attribute access to dunder properties (`__class__`, `__globals__`, etc.) and arbitrary calls are blocked.

## Security Architecture

- **Binding:** Defaults to `127.0.0.1:8000`. Non-localhost binding automatically enables authentication enforcement.
- **Credential Vault:** Uses `cryptography.fernet.Fernet` (AES-128-CBC with PKCS7 padding and HMAC-SHA256 authentication). Master keys are stored in the OS keyring when available, or in `<DATA_DIR>/.vault.key` with owner-only file permissions. Secrets are never returned in plaintext to the frontend API after creation and are redacted from execution logs and JSON exports.
- **SSRF Protection:** Network nodes resolve target hostnames and block loopback, link-local, multicast, and private RFC1918/ULA IP ranges unless explicitly enabled via `OPENFLOW_ALLOW_LOCAL_NETWORK_HTTP=true`.
- **File Sandboxing:** Local file automation nodes canonicalize all paths (`Path.resolve()`) and reject any path outside `OPENFLOW_ALLOWED_FILE_DIRS` to prevent path traversal.
- **Extension Trust Model:** Local extensions are NOT sandboxed in an OS container; they run in-process in Python and must declare their required permissions (`network`, `filesystem`, `credentials`). OpenFlow clearly documents this trust boundary and allows disabling extensions globally via `OPENFLOW_ENABLE_EXTENSIONS=false`.
