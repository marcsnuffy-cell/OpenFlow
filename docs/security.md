# Security Model & Operations

## Security Architecture

- **Localhost Default:** OpenFlow listens on `127.0.0.1:8000` by default. Setting `OPENFLOW_HOST=0.0.0.0` automatically enables mandatory Bearer authentication (`POST /api/auth/login` using `OPENFLOW_ADMIN_PASSWORD` verified via PBKDF2-HMAC-SHA256).
- **Encrypted Credential Vault:** Credentials are encrypted with Fernet (AES-128-CBC + HMAC-SHA256). The master key is stored in the OS keyring when available, or in `<DATA_DIR>/.vault.key` with owner-only permissions. Plaintext values are never returned by the API after creation and are redacted from execution logs and workspace JSON backups.
- **Safe Expressions:** `{{ ... }}` expressions use an AST allowlist (`openflow/expressions.py`) and never invoke Python `eval()` or `exec()`.
- **SSRF Guard:** Outbound HTTP nodes block private, loopback, link-local, and cloud metadata IP ranges by default. Set `OPENFLOW_ALLOW_LOCAL_NETWORK_HTTP=true` only if you intentionally call trusted LAN services.
- **File Sandbox:** Local file nodes resolve canonical paths and refuse any path outside `OPENFLOW_ALLOWED_FILE_DIRS` (default `./data/sandbox`). ZIP extraction validates every member path against Zip-Slip traversal.
- **Extension Trust:** Local Python extensions execute in-process and are **not** container-sandboxed. Only load extensions you have audited.

## Backup & Restoration

- **Portable JSON Export:** `GET /api/backup/export` (or **Settings -> Export Workspace JSON**) exports all workflows and non-secret global variables.
- **SQLite Online Snapshot:** `POST /api/backup/sqlite` (or **Settings -> Create SQLite Snapshot**) creates a consistent point-in-time `.db` backup inside `data/backups/` using SQLite's online backup API.
- **Upgrades:** Pull updates, run `uv sync` and `uv run alembic upgrade head` inside `apps/api`, and rebuild `apps/web`.

## Known Limitations (v0.1.0)

- **At-most-once / best-effort external side effects:** OpenFlow does not guarantee exactly-once delivery to external HTTP/SMTP/webhook services across crashes or network timeouts.
- **OAuth2 providers:** Interactive OAuth2 flows for Gmail, Google Sheets, and Google Calendar are planned for a future milestone and are intentionally omitted from the current node catalogue.
- **Single-process scheduler:** APScheduler runs in-process with the FastAPI server; run a single API worker process when using scheduled triggers so jobs are not duplicated.
- **Extension isolation:** Extensions run in the backend Python process; subprocess/container isolation is planned for Phase 4.
