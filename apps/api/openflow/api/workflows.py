"""Workflow management, validation, execution, import/export, and bulk actions API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.engine import ExecutionValidationError, get_workflow_engine
from openflow.models import Execution, Workflow
from openflow.scheduler import get_scheduler
from openflow.schemas import (
    CURRENT_SCHEMA_VERSION,
    ExecuteWorkflowRequest,
    ExecutionDetailResponse,
    TestNodeRequest,
    ValidationResult,
    WorkflowBulkAction,
    WorkflowCreate,
    WorkflowDefinition,
    WorkflowExportPackage,
    WorkflowImportRequest,
    WorkflowListResponse,
    WorkflowResponse,
    WorkflowSettings,
    WorkflowUpdate,
)
from openflow.validator import migrate_workflow_definition, validate_workflow_definition

router = APIRouter(prefix="/api/workflows", tags=["workflows"], dependencies=[Depends(require_auth)])


def _extract_webhook_path(definition: dict[str, Any]) -> str | None:
    for node in definition.get("nodes", []):
        if node.get("type") == "trigger.webhook" and not node.get("disabled"):
            path = str((node.get("config") or {}).get("path", "")).strip().strip("/")
            if path:
                return path
    return None


@router.get("", response_model=WorkflowListResponse)
async def list_workflows(
    search: str = Query(default=""),
    tag: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    archived: bool = Query(default=False),
    favorites_only: bool = Query(default=False),
    sort_by: str = Query(default="updated_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> WorkflowListResponse:
    stmt = select(Workflow).where(Workflow.is_archived.is_(archived))
    if favorites_only:
        stmt = stmt.where(Workflow.is_favorite.is_(True))
    if status_filter:
        stmt = stmt.where(Workflow.status == status_filter)
    if search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where((Workflow.name.ilike(pattern)) | (Workflow.description.ilike(pattern)))

    sort_col = {
        "name": Workflow.name,
        "created_at": Workflow.created_at,
        "updated_at": Workflow.updated_at,
        "status": Workflow.status,
    }.get(sort_by, Workflow.updated_at)
    stmt = stmt.order_by(asc(sort_col) if sort_dir == "asc" else desc(sort_col))

    all_rows = list((await session.execute(stmt)).scalars().all())
    if tag.strip():
        needle = tag.strip().lower()
        all_rows = [w for w in all_rows if any(t.lower() == needle for t in (w.tags or []))]

    total = len(all_rows)
    start = (page - 1) * page_size
    page_items = all_rows[start : start + page_size]

    return WorkflowListResponse(
        items=[WorkflowResponse.model_validate(w) for w in page_items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    definition_dict = payload.definition.model_dump()
    webhook_path = _extract_webhook_path(definition_dict)

    if webhook_path:
        existing = await session.execute(select(Workflow).where(Workflow.webhook_path == webhook_path))
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Webhook path '/{webhook_path}' is already used by another workflow.",
            )

    wf = Workflow(
        name=payload.name.strip(),
        description=payload.description.strip(),
        schema_version=payload.schema_version,
        status="active" if payload.is_active else payload.status,
        is_active=payload.is_active,
        is_favorite=payload.is_favorite,
        tags=[t.strip() for t in payload.tags if t.strip()],
        definition=definition_dict,
        settings=payload.settings.model_dump(),
        webhook_path=webhook_path,
    )
    session.add(wf)
    await session.commit()
    await session.refresh(wf)
    get_scheduler().sync_workflow(wf)
    return WorkflowResponse.model_validate(wf)


@router.post("/validate", response_model=ValidationResult)
async def validate_workflow(definition: WorkflowDefinition) -> ValidationResult:
    return validate_workflow_definition(definition, schema_version=CURRENT_SCHEMA_VERSION)


@router.post("/test-node")
async def test_single_node(payload: TestNodeRequest) -> dict[str, Any]:
    try:
        return await get_workflow_engine().test_single_node(
            payload.node, payload.input_data, payload.variables
        )
    except Exception as exc:
        return {
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "output": None,
            "logs": [],
        }


@router.post("/import", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def import_workflow(
    payload: WorkflowImportRequest,
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    migrated = migrate_workflow_definition(payload.model_dump())
    validation = validate_workflow_definition(
        migrated["definition"], schema_version=migrated["schema_version"]
    )
    if not validation.valid:
        errors = "; ".join(i.message for i in validation.issues if i.level == "error")
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=errors)

    webhook_path = _extract_webhook_path(migrated["definition"])
    if webhook_path:
        exists = await session.execute(select(Workflow).where(Workflow.webhook_path == webhook_path))
        if exists.scalar_one_or_none() is not None:
            webhook_path = None

    wf = Workflow(
        name=migrated["name"],
        description=migrated.get("description", ""),
        schema_version=migrated["schema_version"],
        status="draft",
        is_active=False,
        tags=migrated.get("tags", []),
        definition=migrated["definition"],
        settings=migrated.get("settings", WorkflowSettings().model_dump()),
        webhook_path=webhook_path,
    )
    session.add(wf)
    await session.commit()
    await session.refresh(wf)
    return WorkflowResponse.model_validate(wf)


@router.post("/bulk")
async def bulk_workflow_action(
    payload: WorkflowBulkAction,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    result = await session.execute(select(Workflow).where(Workflow.id.in_(payload.ids)))
    workflows = list(result.scalars().all())
    affected = 0
    scheduler = get_scheduler()

    for wf in workflows:
        affected += 1
        if payload.action == "archive":
            wf.is_archived = True
            wf.is_active = False
            wf.status = "paused"
            scheduler.remove_workflow_jobs(wf.id)
        elif payload.action == "unarchive":
            wf.is_archived = False
        elif payload.action == "activate":
            wf.is_active = True
            wf.is_archived = False
            wf.status = "active"
            scheduler.sync_workflow(wf)
        elif payload.action == "pause":
            wf.is_active = False
            wf.status = "paused"
            scheduler.remove_workflow_jobs(wf.id)
        elif payload.action == "favorite":
            wf.is_favorite = True
        elif payload.action == "unfavorite":
            wf.is_favorite = False
        elif payload.action == "delete":
            scheduler.remove_workflow_jobs(wf.id)
            await session.delete(wf)

    await session.commit()
    return {"action": payload.action, "affected": affected}


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: str, session: AsyncSession = Depends(get_session)
) -> WorkflowResponse:
    wf = await session.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    return WorkflowResponse.model_validate(wf)


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    wf = await session.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")

    if payload.name is not None:
        wf.name = payload.name.strip()
    if payload.description is not None:
        wf.description = payload.description.strip()
    if payload.tags is not None:
        wf.tags = [t.strip() for t in payload.tags if t.strip()]
    if payload.is_favorite is not None:
        wf.is_favorite = payload.is_favorite
    if payload.is_archived is not None:
        wf.is_archived = payload.is_archived
        if wf.is_archived:
            wf.is_active = False
            wf.status = "paused"
    if payload.is_active is not None:
        wf.is_active = payload.is_active
        wf.status = "active" if payload.is_active else "paused"
    elif payload.status is not None:
        wf.status = payload.status
        wf.is_active = payload.status == "active"

    if payload.definition is not None:
        definition_dict = payload.definition.model_dump()
        new_hook = _extract_webhook_path(definition_dict)
        if new_hook and new_hook != wf.webhook_path:
            conflict = await session.execute(
                select(Workflow).where(Workflow.webhook_path == new_hook, Workflow.id != wf.id)
            )
            if conflict.scalar_one_or_none() is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Webhook path '/{new_hook}' is already in use.",
                )
        wf.definition = definition_dict
        wf.webhook_path = new_hook

    if payload.settings is not None:
        wf.settings = payload.settings.model_dump()

    await session.commit()
    await session.refresh(wf)
    get_scheduler().sync_workflow(wf)
    return WorkflowResponse.model_validate(wf)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    wf = await session.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    get_scheduler().remove_workflow_jobs(wf.id)
    await session.delete(wf)
    await session.commit()


@router.post("/{workflow_id}/duplicate", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def duplicate_workflow(
    workflow_id: str, session: AsyncSession = Depends(get_session)
) -> WorkflowResponse:
    wf = await session.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    copy_wf = Workflow(
        name=f"{wf.name} (Copy)",
        description=wf.description,
        schema_version=wf.schema_version,
        status="draft",
        is_active=False,
        is_archived=False,
        is_favorite=False,
        tags=list(wf.tags or []),
        definition=dict(wf.definition or {}),
        settings=dict(wf.settings or {}),
        webhook_path=None,
    )
    session.add(copy_wf)
    await session.commit()
    await session.refresh(copy_wf)
    return WorkflowResponse.model_validate(copy_wf)


@router.get("/{workflow_id}/export", response_model=WorkflowExportPackage)
async def export_workflow(
    workflow_id: str, session: AsyncSession = Depends(get_session)
) -> WorkflowExportPackage:
    wf = await session.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    return WorkflowExportPackage(
        schema_version=wf.schema_version,
        exported_at=datetime.now(UTC),
        name=wf.name,
        description=wf.description,
        tags=list(wf.tags or []),
        definition=WorkflowDefinition.model_validate(wf.definition or {}),
        settings=WorkflowSettings.model_validate(wf.settings or {}),
    )


@router.post("/{workflow_id}/execute", response_model=ExecutionDetailResponse)
async def execute_workflow_endpoint(
    workflow_id: str,
    payload: ExecuteWorkflowRequest | None = None,
    session: AsyncSession = Depends(get_session),
) -> ExecutionDetailResponse:
    try:
        execution, _ = await get_workflow_engine().execute_workflow(
            workflow_id,
            trigger_type="manual",
            trigger_payload=(payload.payload if payload else {}),
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ExecutionValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    stmt = (
        select(Execution)
        .options(selectinload(Execution.steps))
        .where(Execution.id == execution.id)
    )
    loaded = (await session.execute(stmt)).scalar_one()
    return ExecutionDetailResponse.model_validate(loaded)


@router.get("/meta/tags")
async def list_workflow_tags(session: AsyncSession = Depends(get_session)) -> dict[str, list[str]]:
    res = await session.execute(select(Workflow.tags))
    tags: set[str] = set()
    for (tag_list,) in res.all():
        if isinstance(tag_list, list):
            for t in tag_list:
                tags.add(str(t))
    return {"tags": sorted(tags)}


@router.get("/meta/count")
async def workflow_counts(session: AsyncSession = Depends(get_session)) -> dict[str, int]:
    total = (await session.execute(select(func.count(Workflow.id)))).scalar_one()
    return {"total": int(total)}
