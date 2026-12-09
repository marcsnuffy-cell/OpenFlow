"""Loader and validator for shipped OpenFlow workflow templates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openflow.config import get_settings
from openflow.validator import validate_workflow_definition


def load_verified_templates(templates_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load JSON templates and return only those that validate against currently available nodes."""
    target_dir = templates_dir or get_settings().templates_dir
    if not target_dir.exists() or not target_dir.is_dir():
        return []

    templates: list[dict[str, Any]] = []
    for path in sorted(target_dir.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            validation = validate_workflow_definition(
                raw.get("definition", {}),
                schema_version=int(raw.get("schema_version", 1)),
            )
            if not validation.valid:
                continue
            raw["file_name"] = path.name
            raw["validated"] = True
            templates.append(raw)
        except Exception:
            continue
    return templates
