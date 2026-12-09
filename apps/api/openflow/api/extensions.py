"""Local Extension ecosystem discovery and reload API."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends

from openflow.api.deps import require_auth
from openflow.config import get_settings
from openflow.nodes.registry import get_registry

router = APIRouter(prefix="/api/extensions", tags=["extensions"], dependencies=[Depends(require_auth)])


@router.get("")
async def list_extensions() -> dict[str, Any]:
    settings = get_settings()
    exts = get_registry().list_extensions()
    return {
        "enabled": settings.enable_extensions,
        "extensions_dir": str(settings.extensions_dir),
        "total": len(exts),
        "items": [asdict(e) for e in exts],
    }


@router.post("/reload")
async def reload_extensions() -> dict[str, Any]:
    exts = get_registry().load_local_extensions()
    return {
        "reloaded": len(exts),
        "items": [asdict(e) for e in exts],
    }
