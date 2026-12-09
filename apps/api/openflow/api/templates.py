"""Verified workflow templates API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.models import Workflow
from openflow.schemas import WorkflowResponse
from openflow.templates_loader import load_verified_templates

router = APIRouter(prefix="/api/templates", tags=["templates"], dependencies=[Depends(require_auth)])


@router.get("")
async def list_templates(category: str = "", search: str = "") -> dict[str, Any]:
    templates = load_verified_templates()
    if category.strip():
        templates = [t for t in templates if str(t.get("category", "")).lower() == category.strip().lower()]
    if search.strip():
        needle = search.strip().lower()
        templates = [
            t
            for t in templates
            if needle in str(t.get("name", "")).lower()
            or needle in str(t.get("description", "")).lower()
        ]
    return {"total": len(templates), "items": templates}


@router.post("/{template_id}/import", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def import_template(
    template_id: str, session: AsyncSession = Depends(get_session)
) -> WorkflowResponse:
    templates = load_verified_templates()
    match = next((t for t in templates if t.get("id") == template_id), None)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")

    wf = Workflow(
        name=str(match["name"]),
        description=str(match.get("description", "")),
        schema_version=int(match.get("schema_version", 1)),
        status="draft",
        is_active=False,
        tags=list(match.get("tags", [])),
        definition=match["definition"],
        settings=match.get("settings", {}),
    )
    session.add(wf)
    await session.commit()
    await session.refresh(wf)
    return WorkflowResponse.model_validate(wf)
