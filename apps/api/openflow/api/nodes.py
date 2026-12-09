"""Node catalog and implemented integrations discovery API."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Depends

from openflow.api.deps import require_auth
from openflow.nodes.registry import get_registry

router = APIRouter(prefix="/api", tags=["nodes"], dependencies=[Depends(require_auth)])


@router.get("/nodes")
async def list_nodes(category: str = "") -> dict[str, Any]:
    specs = get_registry().list_specs()
    if category.strip():
        specs = [s for s in specs if s.category == category.strip()]
    return {
        "total": len(specs),
        "items": [s.model_dump() for s in specs],
    }


@router.get("/integrations")
async def list_integrations() -> dict[str, Any]:
    """Return ONLY actually implemented integrations grouped by category."""
    specs = get_registry().list_specs()
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for spec in specs:
        by_category[spec.category].append(
            {
                "type": spec.type,
                "name": spec.name,
                "description": spec.description,
                "icon": spec.icon,
                "color": spec.color,
                "credential_provider": spec.credential_provider,
                "permissions": spec.permissions,
                "is_optional": spec.is_optional,
                "source": spec.source,
            }
        )
    return {
        "total_nodes": len(specs),
        "categories": [
            {"category": cat, "count": len(items), "nodes": items}
            for cat, items in by_category.items()
        ],
    }
