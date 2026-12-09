"""Workflow definition and DAG validation layer."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from croniter import croniter

from openflow.nodes.registry import get_registry
from openflow.schemas import (
    CURRENT_SCHEMA_VERSION,
    ValidationIssue,
    ValidationResult,
    WorkflowDefinition,
)


def migrate_workflow_definition(raw_data: dict[str, Any]) -> dict[str, Any]:
    """Migrate older workflow schema versions forward to CURRENT_SCHEMA_VERSION."""
    version = int(raw_data.get("schema_version", 1))
    if version > CURRENT_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported workflow schema_version {version}. Maximum supported is {CURRENT_SCHEMA_VERSION}."
        )
    migrated = dict(raw_data)
    migrated["schema_version"] = CURRENT_SCHEMA_VERSION
    return migrated


def validate_workflow_definition(
    definition: WorkflowDefinition | dict[str, Any],
    *,
    schema_version: int = CURRENT_SCHEMA_VERSION,
) -> ValidationResult:
    """Validate workflow structure, node types, required fields, triggers, and acyclicity (DAG)."""
    issues: list[ValidationIssue] = []

    if schema_version < 1 or schema_version > CURRENT_SCHEMA_VERSION:
        issues.append(
            ValidationIssue(
                level="error",
                code="UNSUPPORTED_SCHEMA_VERSION",
                message=f"Schema version {schema_version} is not supported (expected 1..{CURRENT_SCHEMA_VERSION}).",
            )
        )

    try:
        wf = (
            definition
            if isinstance(definition, WorkflowDefinition)
            else WorkflowDefinition.model_validate(definition)
        )
    except Exception as exc:
        issues.append(
            ValidationIssue(
                level="error",
                code="INVALID_DEFINITION",
                message=f"Workflow definition is malformed: {exc}",
            )
        )
        return ValidationResult(valid=False, issues=issues)

    if not wf.nodes:
        issues.append(
            ValidationIssue(
                level="error",
                code="EMPTY_WORKFLOW",
                message="Workflow must contain at least one node.",
            )
        )
        return ValidationResult(valid=False, issues=issues)

    registry = get_registry()
    node_ids: set[str] = set()
    trigger_count = 0

    for node in wf.nodes:
        if node.id in node_ids:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="DUPLICATE_NODE_ID",
                    message=f"Duplicate node id '{node.id}'.",
                    node_id=node.id,
                )
            )
        node_ids.add(node.id)

        spec = registry.get_spec(node.type)
        if spec is None:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="UNKNOWN_NODE_TYPE",
                    message=f"Unknown or unavailable node type '{node.type}'.",
                    node_id=node.id,
                )
            )
            continue

        if spec.category == "trigger":
            trigger_count += 1

        # Required fields check
        for field in spec.fields:
            if field.required:
                val = node.config.get(field.name)
                if val is None or (isinstance(val, str) and not val.strip()):
                    issues.append(
                        ValidationIssue(
                            level="error",
                            code="MISSING_REQUIRED_FIELD",
                            message=f"Node '{node.label or node.id}' is missing required field '{field.label}'.",
                            node_id=node.id,
                        )
                    )

        # Cron expression validation
        if node.type == "trigger.cron":
            expr = str(node.config.get("cron", "")).strip()
            if expr and not croniter.is_valid(expr):
                issues.append(
                    ValidationIssue(
                        level="error",
                        code="INVALID_CRON",
                        message=f"Invalid cron expression '{expr}' on node '{node.label or node.id}'.",
                        node_id=node.id,
                    )
                )

        if node.type == "trigger.interval":
            raw_sec = node.config.get("seconds", 60)
            try:
                if float(raw_sec) < 5:
                    issues.append(
                        ValidationIssue(
                            level="error",
                            code="INVALID_INTERVAL",
                            message="Interval scheduler requires at least 5 seconds.",
                            node_id=node.id,
                        )
                    )
            except (TypeError, ValueError):
                issues.append(
                    ValidationIssue(
                        level="error",
                        code="INVALID_INTERVAL",
                        message="Interval seconds must be a number.",
                        node_id=node.id,
                    )
                )

    if trigger_count == 0:
        issues.append(
            ValidationIssue(
                level="warning",
                code="NO_TRIGGER_NODE",
                message="Workflow has no explicit trigger node; execution will start from root nodes.",
            )
        )

    # Validate edges & check DAG cycles via Kahn's topological sort
    adjacency: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {nid: 0 for nid in node_ids}
    edge_ids: set[str] = set()

    for edge in wf.edges:
        if edge.id in edge_ids:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="DUPLICATE_EDGE_ID",
                    message=f"Duplicate edge id '{edge.id}'.",
                )
            )
        edge_ids.add(edge.id)

        if edge.source not in node_ids:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="BROKEN_EDGE_SOURCE",
                    message=f"Edge '{edge.id}' references missing source node '{edge.source}'.",
                )
            )
            continue
        if edge.target not in node_ids:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="BROKEN_EDGE_TARGET",
                    message=f"Edge '{edge.id}' references missing target node '{edge.target}'.",
                )
            )
            continue
        if edge.source == edge.target:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="SELF_LOOP_CYCLE",
                    message=f"Node '{edge.source}' cannot connect directly to itself. Use a Loop node for iteration.",
                    node_id=edge.source,
                )
            )
            continue

        adjacency[edge.source].append(edge.target)
        in_degree[edge.target] += 1

    queue = deque([nid for nid, deg in in_degree.items() if deg == 0])
    visited = 0
    while queue:
        current = queue.popleft()
        visited += 1
        for nxt in adjacency[current]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if visited < len(node_ids):
        cyclic_nodes = sorted([nid for nid, deg in in_degree.items() if deg > 0])
        issues.append(
            ValidationIssue(
                level="error",
                code="CYCLE_DETECTED",
                message=(
                    f"Unsupported cycle detected involving nodes: {', '.join(cyclic_nodes)}. "
                    "Use the Loop node for controlled iteration."
                ),
                node_id=cyclic_nodes[0] if cyclic_nodes else None,
            )
        )

    has_errors = any(issue.level == "error" for issue in issues)
    return ValidationResult(valid=not has_errors, issues=issues)
