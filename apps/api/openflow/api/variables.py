"""Reusable global and workflow-scoped variables API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.models import Variable
from openflow.schemas import VariableCreate, VariableResponse, VariableUpdate
from openflow.vault import REDACTED

router = APIRouter(prefix="/api/variables", tags=["variables"], dependencies=[Depends(require_auth)])


def _serialize_var(var: Variable) -> VariableResponse:
    resp = VariableResponse.model_validate(var)
    if resp.is_secret:
        resp.value = REDACTED
    return resp


@router.get("", response_model=list[VariableResponse])
async def list_variables(
    scope: str = Query(default=""),
    workflow_id: str = Query(default=""),
    session: AsyncSession = Depends(get_session),
) -> list[VariableResponse]:
    stmt = select(Variable).order_by(Variable.scope.asc(), Variable.key.asc())
    if scope.strip():
        stmt = stmt.where(Variable.scope == scope.strip())
    if workflow_id.strip():
        stmt = stmt.where(Variable.workflow_id == workflow_id.strip())
    rows = list((await session.execute(stmt)).scalars().all())
    return [_serialize_var(v) for v in rows]


@router.post("", response_model=VariableResponse, status_code=status.HTTP_201_CREATED)
async def create_variable(
    payload: VariableCreate,
    session: AsyncSession = Depends(get_session),
) -> VariableResponse:
    if payload.scope == "workflow" and not payload.workflow_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="workflow_id is required when scope is 'workflow'.",
        )
    wf_id = payload.workflow_id if payload.scope == "workflow" else None
    dup_stmt = select(Variable).where(
        Variable.scope == payload.scope,
        Variable.key == payload.key.strip(),
        Variable.workflow_id.is_(None) if wf_id is None else Variable.workflow_id == wf_id,
    )
    if (await session.execute(dup_stmt)).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Variable '{payload.key}' already exists in scope '{payload.scope}'.",
        )

    var = Variable(
        key=payload.key.strip(),
        value=payload.value,
        scope=payload.scope,
        workflow_id=wf_id,
        description=payload.description.strip(),
        is_secret=payload.is_secret,
    )
    session.add(var)
    await session.commit()
    await session.refresh(var)
    return _serialize_var(var)


@router.patch("/{variable_id}", response_model=VariableResponse)
async def update_variable(
    variable_id: str,
    payload: VariableUpdate,
    session: AsyncSession = Depends(get_session),
) -> VariableResponse:
    var = await session.get(Variable, variable_id)
    if var is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variable not found.")
    if payload.value is not None:
        var.value = payload.value
    if payload.description is not None:
        var.description = payload.description.strip()
    if payload.is_secret is not None:
        var.is_secret = payload.is_secret
    await session.commit()
    await session.refresh(var)
    return _serialize_var(var)


@router.delete("/{variable_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_variable(
    variable_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    var = await session.get(Variable, variable_id)
    if var is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variable not found.")
    await session.delete(var)
    await session.commit()
