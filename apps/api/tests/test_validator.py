"""Tests for workflow definition validation, cycle detection, and schema migration."""

from __future__ import annotations

import pytest

from openflow.validator import migrate_workflow_definition, validate_workflow_definition


def test_valid_simple_workflow(test_env) -> None:
    definition = {
        "nodes": [
            {"id": "n1", "type": "trigger.manual", "label": "Start", "config": {}},
            {
                "id": "n2",
                "type": "data.text_format",
                "label": "Format",
                "config": {"template": "Hello {{ $input.name }}", "operation": "upper"},
            },
        ],
        "edges": [{"id": "e1", "source": "n1", "target": "n2"}],
    }
    res = validate_workflow_definition(definition)
    assert res.valid is True
    assert not any(i.level == "error" for i in res.issues)


def test_rejects_cycle_explicitly(test_env) -> None:
    definition = {
        "nodes": [
            {"id": "a", "type": "trigger.manual", "config": {}},
            {"id": "b", "type": "logic.transform", "config": {"mapping": {"x": 1}}},
            {"id": "c", "type": "logic.transform", "config": {"mapping": {"y": 2}}},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b"},
            {"id": "e2", "source": "b", "target": "c"},
            {"id": "e3", "source": "c", "target": "b"},
        ],
    }
    res = validate_workflow_definition(definition)
    assert res.valid is False
    codes = {i.code for i in res.issues}
    assert "CYCLE_DETECTED" in codes


def test_rejects_unknown_node_and_invalid_cron(test_env) -> None:
    definition = {
        "nodes": [
            {"id": "n1", "type": "trigger.cron", "config": {"cron": "not a cron"}},
            {"id": "n2", "type": "nonexistent.magic", "config": {}},
        ],
        "edges": [{"id": "e1", "source": "n1", "target": "n2"}],
    }
    res = validate_workflow_definition(definition)
    assert res.valid is False
    codes = {i.code for i in res.issues}
    assert "INVALID_CRON" in codes
    assert "UNKNOWN_NODE_TYPE" in codes


def test_rejects_future_schema_version() -> None:
    with pytest.raises(ValueError, match="Unsupported workflow schema_version"):
        migrate_workflow_definition({"schema_version": 99, "name": "future"})
