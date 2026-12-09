"""Tests for APScheduler synchronization and unexpected-shutdown crash recovery."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from openflow.database import get_session_factory
from openflow.engine import get_workflow_engine
from openflow.models import Execution, Notification, Workflow
from openflow.scheduler import WorkflowScheduler


async def test_scheduler_syncs_cron_and_interval_workflows(test_env: Path) -> None:
    async with get_session_factory()() as session:
        wf = Workflow(
            name="Scheduled Job",
            is_active=True,
            status="active",
            definition={
                "nodes": [
                    {"id": "c1", "type": "trigger.cron", "config": {"cron": "*/10 * * * *"}},
                    {"id": "i1", "type": "trigger.interval", "config": {"seconds": 60}},
                ],
                "edges": [],
            },
        )
        session.add(wf)
        await session.commit()
        await session.refresh(wf)

    sched = WorkflowScheduler()
    await sched.start()
    try:
        jobs = sched.list_jobs()
        assert len(jobs) == 2
        sched.remove_workflow_jobs(wf.id)
        assert len(sched.list_jobs()) == 0
    finally:
        sched.stop()


async def test_crash_recovery_marks_stale_runs_interrupted(test_env: Path) -> None:
    async with get_session_factory()() as session:
        wf = Workflow(
            name="Crash Victim",
            definition={"nodes": [{"id": "t", "type": "trigger.manual", "config": {}}], "edges": []},
        )
        session.add(wf)
        await session.commit()
        await session.refresh(wf)

        stale = Execution(workflow_id=wf.id, workflow_name=wf.name, status="running")
        session.add(stale)
        await session.commit()
        stale_id = stale.id

    recovered = await get_workflow_engine().recover_interrupted_executions()
    assert recovered == 1

    async with get_session_factory()() as session:
        reloaded = await session.get(Execution, stale_id)
        assert reloaded is not None
        assert reloaded.status == "interrupted"
        assert "unexpected process shutdown" in (reloaded.error_message or "")

        notifs = list((await session.execute(select(Notification))).scalars().all())
        assert len(notifs) >= 1
