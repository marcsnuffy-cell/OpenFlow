"""Execution history inspection, retry, cancellation, and pruning API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.engine import ExecutionValidationError, get_workflow_engine
from openflow.models import Execution
from openflow.schemas import ExecutionDetailResponse, ExecutionListResponse, ExecutionResponse

router = APIRouter(prefix="/api/executions", tags=["executions"], dependencies=[Depends(require_auth)])


@router.get("", response_model=ExecutionListResponse)
async def list_executions(
    workflow_id: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    trigger_type: str = Query(default=""),
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> ExecutionListResponse:
    stmt = select(Execution)
    count_stmt = select(func.count(Execution.id))

    if workflow_id.strip():
        stmt = stmt.where(Execution.workflow_id == workflow_id.strip())
        count_stmt = count_stmt.where(Execution.workflow_id == workflow_id.strip())
    if status_filter.strip():
        stmt = stmt.where(Execution.status == status_filter.strip())
        count_stmt = count_stmt.where(Execution.status == status_filter.strip())
    if trigger_type.strip():
        stmt = stmt.where(Execution.trigger_type == trigger_type.strip())
        count_stmt = count_stmt.where(Execution.trigger_type == trigger_type.strip())
    if search.strip():
        pattern = f"%{search.strip()}%"
        cond = (Execution.workflow_name.ilike(pattern)) | (Execution.error_message.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int((await session.execute(count_stmt)).scalar_one())
    stmt = stmt.order_by(desc(Execution.started_at)).offset((page - 1) * page_size).limit(page_size)
    rows = list((await session.execute(stmt)).scalars().all())
    return ExecutionListResponse(
        items=[ExecutionResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{execution_id}", response_model=ExecutionDetailResponse)
async def get_execution(
    execution_id: str, session: AsyncSession = Depends(get_session)
) -> ExecutionDetailResponse:
    stmt = select(Execution).options(selectinload(Execution.steps)).where(Execution.id == execution_id)
    ex = (await session.execute(stmt)).scalar_one_or_none()
    if ex is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    return ExecutionDetailResponse.model_validate(ex)


@router.post("/{execution_id}/cancel")
async def cancel_execution(execution_id: str) -> dict[str, object]:
    cancelled = get_workflow_engine().cancel_execution(execution_id)
    return {"execution_id": execution_id, "cancellation_requested": cancelled}


@router.post("/{execution_id}/retry", response_model=ExecutionDetailResponse)
async def retry_execution(
    execution_id: str, session: AsyncSession = Depends(get_session)
) -> ExecutionDetailResponse:
    prev = await session.get(Execution, execution_id)
    if prev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    try:
        new_exec, _ = await get_workflow_engine().execute_workflow(
            prev.workflow_id,
            trigger_type="retry",
            trigger_payload=prev.trigger_payload or {},
            retried_from_id=prev.id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ExecutionValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    stmt = select(Execution).options(selectinload(Execution.steps)).where(Execution.id == new_exec.id)
    loaded = (await session.execute(stmt)).scalar_one()
    return ExecutionDetailResponse.model_validate(loaded)


@router.delete("/{execution_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_execution(
    execution_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    ex = await session.get(Execution, execution_id)
    if ex is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    await session.delete(ex)
    await session.commit()


@router.post("/prune")
async def prune_executions(
    keep: int = Query(default=1000, ge=10, le=100000),
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    deleted = await get_workflow_engine().prune_old_executions(session, max_records=keep)
    return {"deleted": deleted}
