# Backup, Recovery, and Upgrades

## Exporting Portable Workspace Backups

To export all workflows and non-secret global variables as human-readable JSON:

- **UI:** Navigate to **Settings -> Export Workspace JSON**.
- **API:** `GET http://127.0.0.1:8000/api/backup/export`

Encrypted credentials and secret variables are intentionally omitted from JSON exports so backups can be safely archived or version-controlled.

## Creating Consistent SQLite Snapshots

OpenFlow runs SQLite in Write-Ahead Logging (`WAL`) mode. Never copy `openflow.db` blindly while the backend is writing without copying `-wal` / `-shm`. Instead use the built-in SQLite online backup endpoint:

- **UI:** Navigate to **Settings -> Create SQLite Snapshot**
- **API:** `POST http://127.0.0.1:8000/api/backup/sqlite`

Backups are written to `<OPENFLOW_DATA_DIR>/backups/openflow-backup-YYYYMMDD-HHMMSS.db`.

## Crash Recovery

If the OpenFlow backend terminates unexpectedly mid-execution, restarting the server automatically inspects the `executions` table for runs stuck in `running` or `queued` state and marks them `interrupted` with a notification alert. Inspect the recorded steps in **Executions** before clicking **Retry** so you do not inadvertently duplicate non-idempotent external side effects.

## Upgrading OpenFlow

```bash
# 1. Back up your SQLite database first
# 2. Pull the latest release
cd apps/api
uv sync
uv run alembic upgrade head

cd ../web
npm ci
npm run build
```
