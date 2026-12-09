"""System overview, settings, authentication, and backup/recovery endpoints."""

from __future__ import annotations

import os
from typing import Any

import psutil
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow import __version__
from openflow.api.deps import issue_auth_token, require_auth
from openflow.backup import create_sqlite_backup_file, export_workspace_snapshot
from openflow.config import get_settings
from openflow.database import get_db_journal_mode, get_session
from openflow.models import Credential, Execution, Notification, SettingRecord, Variable, Workflow
from openflow.nodes.registry import get_registry
from openflow.scheduler import get_scheduler
from openflow.schemas import ExecutionResponse
from openflow.vault import get_vault

router = APIRouter(prefix="/api", tags=["system"])


class LoginRequest(BaseModel):
    password: str


class SettingsUpdatePayload(BaseModel):
    theme: str | None = None
    reduced_motion: bool | None = None
    default_retention: int | None = None


@router.get("/health")
async def health_check() -> dict[str, Any]:
    proc = psutil.Process(os.getpid())
    rss_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    journal_mode = await get_db_journal_mode()
    return {
        "status": "ok",
        "version": __version__,
        "rss_memory_mb": rss_mb,
        "sqlite_journal_mode": journal_mode,
        "scheduler_running": get_scheduler().is_running,
        "auth_required": get_settings().effective_auth_required,
    }


@router.post("/auth/login")
async def login(payload: LoginRequest) -> dict[str, str]:
    token = issue_auth_token(payload.password)
    return {"access_token": token, "token_type": "bearer"}


@router.get("/system/overview", dependencies=[Depends(require_auth)])
async def system_overview(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    total_workflows = int(
        (await session.execute(select(func.count(Workflow.id)).where(Workflow.is_archived.is_(False)))).scalar_one()
    )
    active_workflows = int(
        (
            await session.execute(
                select(func.count(Workflow.id)).where(
                    Workflow.is_active.is_(True), Workflow.is_archived.is_(False)
                )
            )
        ).scalar_one()
    )
    archived_workflows = int(
        (await session.execute(select(func.count(Workflow.id)).where(Workflow.is_archived.is_(True)))).scalar_one()
    )
    credentials_count = int((await session.execute(select(func.count(Credential.id)))).scalar_one())
    variables_count = int((await session.execute(select(func.count(Variable.id)))).scalar_one())
    unread_alerts = int(
        (await session.execute(select(func.count(Notification.id)).where(Notification.is_read.is_(False)))).scalar_one()
    )

    status_rows = (
        await session.execute(select(Execution.status, func.count(Execution.id)).group_by(Execution.status))
    ).all()
    exec_counts = {str(st): int(cnt) for st, cnt in status_rows}
    total_executions = sum(exec_counts.values())

    recent_execs = list(
        (await session.execute(select(Execution).order_by(desc(Execution.started_at)).limit(8))).scalars().all()
    )

    proc = psutil.Process(os.getpid())
    rss_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    journal_mode = await get_db_journal_mode()
    sched_jobs = get_scheduler().list_jobs()

    return {
        "version": __version__,
        "workflows": {
            "total": total_workflows,
            "active": active_workflows,
            "archived": archived_workflows,
        },
        "executions": {
            "total": total_executions,
            "succeeded": exec_counts.get("succeeded", 0),
            "failed": exec_counts.get("failed", 0),
            "running": exec_counts.get("running", 0),
            "interrupted": exec_counts.get("interrupted", 0),
            "cancelled": exec_counts.get("cancelled", 0),
        },
        "credentials_count": credentials_count,
        "variables_count": variables_count,
        "nodes_count": len(get_registry().list_specs()),
        "unread_notifications": unread_alerts,
        "scheduled_jobs": sched_jobs,
        "recent_executions": [ExecutionResponse.model_validate(e).model_dump() for e in recent_execs],
        "runtime": {
            "rss_memory_mb": rss_mb,
            "sqlite_journal_mode": journal_mode,
            "vault_key_source": get_vault().key_source,
            "localhost_only": get_settings().is_localhost_binding,
        },
    }


@router.get("/settings", dependencies=[Depends(require_auth)])
async def get_app_settings(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    cfg = get_settings()
    row = await session.get(SettingRecord, "preferences")
    prefs = row.value if row else {"theme": "dark", "reduced_motion": False, "default_retention": cfg.max_history_records}
    return {
        "preferences": prefs,
        "runtime": {
            "host": cfg.host,
            "port": cfg.port,
            "localhost_only": cfg.is_localhost_binding,
            "auth_required": cfg.effective_auth_required,
            "allow_local_network_http": cfg.allow_local_network_http,
            "allowed_file_dirs": [str(p) for p in cfg.resolved_allowed_file_dirs],
            "max_concurrent_executions": cfg.max_concurrent_executions,
            "default_node_timeout_seconds": cfg.default_node_timeout_seconds,
            "max_history_records": cfg.max_history_records,
            "enable_extensions": cfg.enable_extensions,
            "vault_key_source": get_vault().key_source,
            "data_dir": str(cfg.resolved_data_dir),
            "sqlite_journal_mode": await get_db_journal_mode(),
        },
    }


@router.put("/settings", dependencies=[Depends(require_auth)])
async def update_app_settings(
    payload: SettingsUpdatePayload, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    row = await session.get(SettingRecord, "preferences")
    current = dict(row.value) if row else {"theme": "dark", "reduced_motion": False}
    if payload.theme in {"dark", "light", "system"}:
        current["theme"] = payload.theme
    if payload.reduced_motion is not None:
        current["reduced_motion"] = payload.reduced_motion
    if payload.default_retention is not None and 50 <= payload.default_retention <= 100000:
        current["default_retention"] = payload.default_retention

    if row is None:
        session.add(SettingRecord(key="preferences", value=current))
    else:
        row.value = current
    await session.commit()
    return {"preferences": current}


@router.get("/backup/export", dependencies=[Depends(require_auth)])
async def backup_export_json(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return await export_workspace_snapshot(session)


@router.post("/backup/sqlite", dependencies=[Depends(require_auth)])
async def backup_sqlite() -> dict[str, str]:
    try:
        dest = create_sqlite_backup_file()
        return {"backup_file": str(dest)}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
