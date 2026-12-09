"""Webhook ingress router with optional bearer and HMAC-SHA256 authentication."""

from __future__ import annotations

import hmac
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.database import get_session
from openflow.engine import get_workflow_engine
from openflow.models import Credential, Workflow
from openflow.security import verify_hmac_signature
from openflow.vault import get_vault

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


async def _verify_webhook_auth(
    request: Request, raw_body: bytes, trigger_config: dict[str, Any], session: AsyncSession
) -> None:
    auth_mode = str(trigger_config.get("auth_mode", "none"))
    if auth_mode == "none":
        return

    cred_name = str(trigger_config.get("credential_name", "")).strip()
    if not cred_name:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook authentication is enabled but no credential is configured.",
        )

    res = await session.execute(select(Credential).where(Credential.name == cred_name))
    cred = res.scalar_one_or_none()
    if cred is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Webhook credential '{cred_name}' not found.",
        )

    secrets = get_vault().decrypt_secrets(cred.encrypted_payload)
    secret_val = secrets.get("secret") or secrets.get("token") or ""
    if not secret_val:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook credential must include a 'secret' or 'token' key.",
        )

    if auth_mode == "bearer":
        auth_header = request.headers.get("authorization", "")
        provided = auth_header[7:].strip() if auth_header.startswith("Bearer ") else ""
        if not hmac.compare_digest(provided, secret_val):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token.")
    elif auth_mode == "hmac_sha256":
        sig = request.headers.get("x-openflow-signature") or request.headers.get("x-hub-signature-256") or ""
        if not sig or not verify_hmac_signature(raw_body, secret_val, sig):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid HMAC signature.")


@router.api_route("/{hook_path:path}", methods=["GET", "POST"])
async def receive_webhook(
    hook_path: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    slug = hook_path.strip().strip("/")
    res = await session.execute(
        select(Workflow).where(
            Workflow.webhook_path == slug,
            Workflow.is_active.is_(True),
            Workflow.is_archived.is_(False),
        )
    )
    wf = res.scalar_one_or_none()
    if wf is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active workflow listening on webhook '/{slug}'.",
        )

    trigger_node = next(
        (n for n in (wf.definition or {}).get("nodes", []) if n.get("type") == "trigger.webhook"),
        None,
    )
    raw_body = await request.body()
    if trigger_node:
        await _verify_webhook_auth(request, raw_body, trigger_node.get("config") or {}, session)

    body_data: Any = {}
    if raw_body:
        try:
            body_data = await request.json()
        except Exception:
            body_data = {"raw": raw_body.decode("utf-8", errors="replace")}

    payload = {
        "method": request.method,
        "headers": {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in {"authorization", "cookie", "x-openflow-signature"}
        },
        "query": dict(request.query_params),
        "body": body_data,
    }

    execution, custom_resp = await get_workflow_engine().execute_workflow(
        wf.id,
        trigger_type="webhook",
        trigger_payload=payload,
    )

    if custom_resp is not None:
        return JSONResponse(
            status_code=int(custom_resp.get("status_code", 200)),
            content=custom_resp.get("body", {"ok": True}),
        )

    return JSONResponse(
        status_code=200 if execution.status == "succeeded" else 500,
        content={
            "execution_id": execution.id,
            "workflow_id": wf.id,
            "status": execution.status,
            "duration_ms": execution.duration_ms,
        },
    )
