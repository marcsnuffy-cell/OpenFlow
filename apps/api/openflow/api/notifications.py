"""Execution result and failure alert notifications API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.api.deps import require_auth
from openflow.database import get_session
from openflow.models import Notification
from openflow.schemas import NotificationResponse

router = APIRouter(prefix="/api/notifications", tags=["notifications"], dependencies=[Depends(require_auth)])


@router.get("", response_model=list[NotificationResponse])
async def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[NotificationResponse]:
    stmt = select(Notification)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(desc(Notification.created_at)).limit(limit)
    rows = list((await session.execute(stmt)).scalars().all())
    return [NotificationResponse.model_validate(r) for r in rows]


@router.post("/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(
    notification_id: str, session: AsyncSession = Depends(get_session)
) -> NotificationResponse:
    notif = await session.get(Notification, notification_id)
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    await session.commit()
    await session.refresh(notif)
    return NotificationResponse.model_validate(notif)


@router.post("/read-all")
async def mark_all_read(session: AsyncSession = Depends(get_session)) -> dict[str, bool]:
    await session.execute(update(Notification).values(is_read=True))
    await session.commit()
    return {"ok": True}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def clear_notifications(session: AsyncSession = Depends(get_session)) -> None:
    await session.execute(delete(Notification))
    await session.commit()
