"""Backup and export utilities for OpenFlow local-first recovery."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.config import get_settings
from openflow.models import Variable, Workflow
from openflow.schemas import CURRENT_SCHEMA_VERSION


async def export_workspace_snapshot(session: AsyncSession) -> dict[str, Any]:
    """Export all workflows and non-secret variables as portable JSON (secrets excluded)."""
    wf_rows = list((await session.execute(select(Workflow).order_by(Workflow.created_at.asc()))).scalars().all())
    var_rows = list(
        (await session.execute(select(Variable).where(Variable.is_secret.is_(False)))).scalars().all()
    )

    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "exported_at": datetime.now(UTC).isoformat(),
        "note": "Credentials and secret variables are intentionally excluded from JSON backups.",
        "workflows": [
            {
                "name": wf.name,
                "description": wf.description,
                "schema_version": wf.schema_version,
                "tags": wf.tags,
                "is_favorite": wf.is_favorite,
                "is_archived": wf.is_archived,
                "definition": wf.definition,
                "settings": wf.settings,
            }
            for wf in wf_rows
        ],
        "variables": [
            {
                "key": v.key,
                "value": v.value,
                "scope": v.scope,
                "description": v.description,
            }
            for v in var_rows
            if v.scope == "global"
        ],
    }


def create_sqlite_backup_file() -> Path:
    """Create a consistent SQLite snapshot using SQLite's online backup API."""
    settings = get_settings()
    backups_dir = settings.resolved_data_dir / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    dest = backups_dir / f"openflow-backup-{stamp}.db"

    src_url = settings.sync_database_url
    if not src_url.startswith("sqlite:///"):
        raise ValueError("SQLite file backup is only available for file-backed SQLite databases.")
    src_path = Path(src_url.replace("sqlite:///", "", 1))
    if not src_path.exists():
        raise FileNotFoundError(f"Database file not found at {src_path}")

    with sqlite3.connect(str(src_path)) as src_conn, sqlite3.connect(str(dest)) as dst_conn:
        src_conn.backup(dst_conn)
    return dest
