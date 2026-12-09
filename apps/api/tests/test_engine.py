"""Execution engine tests: branching, parallelism, loops, retries, timeouts, error handlers, cancellation."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from openflow.database import get_session_factory
from openflow.engine import ExecutionValidationError, get_workflow_engine
from openflow.models import Execution, Workflow


async def _create_wf(name: str, definition: dict, settings: dict | None = None) -> str:
    async with get_session_factory()() as session:
        wf = Workflow(
            name=name,
            definition=definition,
            settings=settings or {},
        )
        session.add(wf)
        await session.commit()
        await session.refresh(wf)
        return wf.id


async def test_branching_and_parallel_merge(test_env: Path) -> None:
    definition = {
        "nodes": [
            {"id": "start", "type": "trigger.manual", "config": {"default_payload": {"value": 15}}},
            {
                "id": "check",
                "type": "logic.if_else",
                "config": {"left": "{{ $input.value }}", "operator": "gt", "right": "10"},
            },
            {
                "id": "true_branch_a",
                "type": "logic.transform",
                "config": {"mapping": {"branch": "high_a", "double": "{{ $nodes.start.value * 2 }}"}},
            },
            {
                "id": "true_branch_b",
                "type": "logic.transform",
                "config": {"mapping": {"branch": "high_b", "triple": "{{ $nodes.start.value * 3 }}"}},
            },
            {
                "id": "false_branch",
                "type": "logic.transform",
                "config": {"mapping": {"branch": "low"}},
            },
            {"id": "merge", "type": "logic.merge", "config": {"mode": "merge_dict"}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "check"},
            {"id": "e2", "source": "check", "target": "true_branch_a", "source_handle": "true"},
            {"id": "e3", "source": "check", "target": "true_branch_b", "source_handle": "true"},
            {"id": "e4", "source": "check", "target": "false_branch", "source_handle": "false"},
            {"id": "e5", "source": "true_branch_a", "target": "merge"},
            {"id": "e6", "source": "true_branch_b", "target": "merge"},
        ],
    }
    wf_id = await _create_wf("Branch & Parallel", definition)
    execution, _ = await get_workflow_engine().execute_workflow(wf_id)
    assert execution.status == "succeeded"

    async with get_session_factory()() as session:
        loaded = (
            await session.execute(
                select(Execution).options(selectinload(Execution.steps)).where(Execution.id == execution.id)
            )
        ).scalar_one()
        executed_ids = {s.node_id for s in loaded.steps}
        assert "true_branch_a" in executed_ids
        assert "true_branch_b" in executed_ids
        assert "false_branch" not in executed_ids
        merge_step = next(s for s in loaded.steps if s.node_id == "merge")
        assert merge_step.output_data["true_branch_a"]["double"] == 30
        assert merge_step.output_data["true_branch_b"]["triple"] == 45


async def test_loop_and_error_handler_recovery(test_env: Path) -> None:
    definition = {
        "nodes": [
            {"id": "start", "type": "trigger.manual", "config": {"default_payload": {"items": ["a", "b", "c"]}}},
            {
                "id": "loop",
                "type": "logic.loop",
                "config": {"items": "{{ $input.items }}", "item_expression": "{{ upper($item) }}"},
            },
            {"id": "fail_step", "type": "logic.stop", "config": {"reason": "Simulated fault", "fail": True}},
            {
                "id": "recover",
                "type": "logic.error_handler",
                "config": {"fallback_message": "Captured cleanly"},
            },
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "loop"},
            {"id": "e2", "source": "loop", "target": "fail_step"},
            {"id": "e3", "source": "fail_step", "target": "recover", "source_handle": "error"},
        ],
    }
    wf_id = await _create_wf("Loop & Error Recovery", definition)
    execution, _ = await get_workflow_engine().execute_workflow(wf_id)
    assert execution.status == "succeeded"

    async with get_session_factory()() as session:
        loaded = (
            await session.execute(
                select(Execution).options(selectinload(Execution.steps)).where(Execution.id == execution.id)
            )
        ).scalar_one()
        loop_step = next(s for s in loaded.steps if s.node_id == "loop")
        assert loop_step.output_data["results"] == ["A", "B", "C"]
        recover_step = next(s for s in loaded.steps if s.node_id == "recover")
        assert recover_step.output_data["handled"] is True


async def test_invalid_workflow_cannot_execute(test_env: Path) -> None:
    definition = {
        "nodes": [
            {"id": "a", "type": "logic.transform", "config": {"mapping": {"x": 1}}},
            {"id": "b", "type": "logic.transform", "config": {"mapping": {"y": 2}}},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b"},
            {"id": "e2", "source": "b", "target": "a"},
        ],
    }
    wf_id = await _create_wf("Cyclic Invalid", definition)
    with pytest.raises(ExecutionValidationError, match="cycle"):
        await get_workflow_engine().execute_workflow(wf_id)


async def test_workflow_timeout_and_cancellation(test_env: Path) -> None:
    definition = {
        "nodes": [
            {"id": "start", "type": "trigger.manual", "config": {}},
            {"id": "slow", "type": "logic.delay", "config": {"seconds": 5}},
        ],
        "edges": [{"id": "e1", "source": "start", "target": "slow"}],
    }
    wf_id = await _create_wf("Timeout Test", definition, settings={"timeout_seconds": 0.6})
    execution, _ = await get_workflow_engine().execute_workflow(wf_id)
    assert execution.status == "failed"
    assert "timeout" in (execution.error_message or "").lower()

    # Test explicit cancellation
    wf_id2 = await _create_wf("Cancel Test", definition, settings={"timeout_seconds": 30})
    engine = get_workflow_engine()
    task = asyncio.create_task(engine.execute_workflow(wf_id2))
    await asyncio.sleep(0.25)
    assert len(engine._active_tasks) >= 1
    active_id = next(iter(engine._active_tasks.keys()))
    assert engine.cancel_execution(active_id) is True
    cancelled_exec, _ = await task
    assert cancelled_exec.status == "cancelled"
