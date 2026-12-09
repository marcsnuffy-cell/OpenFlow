"""Lightweight APScheduler wrapper syncing active cron & interval workflows."""

from __future__ import annotations

import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select

from openflow.database import get_session_factory
from openflow.engine import get_workflow_engine
from openflow.models import Workflow

logger = logging.getLogger("openflow.scheduler")


class WorkflowScheduler:
    """Manages scheduled workflow triggers in-process without external workers."""

    def __init__(self) -> None:
        self._scheduler = AsyncIOScheduler(timezone="UTC")
        self._started = False

    @property
    def is_running(self) -> bool:
        return self._started and self._scheduler.running

    async def start(self) -> None:
        if not self._started:
            self._scheduler.start()
            self._started = True
        await self.sync_all_workflows()

    def stop(self) -> None:
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False

    def list_jobs(self) -> list[dict[str, Any]]:
        if not self._started:
            return []
        jobs = []
        for job in self._scheduler.get_jobs():
            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger),
                }
            )
        return jobs

    async def _trigger_scheduled_run(self, workflow_id: str, trigger_type: str) -> None:
        try:
            await get_workflow_engine().execute_workflow(
                workflow_id,
                trigger_type=trigger_type,
                trigger_payload={"scheduled": True},
            )
        except Exception as exc:
            logger.warning("Scheduled execution for workflow %s failed: %s", workflow_id, exc)

    def remove_workflow_jobs(self, workflow_id: str) -> None:
        if not self._started:
            return
        for job in list(self._scheduler.get_jobs()):
            if job.id.startswith(f"wf:{workflow_id}:"):
                self._scheduler.remove_job(job.id)

    def sync_workflow(self, workflow: Workflow) -> int:
        """Synchronize cron and interval trigger nodes for a single workflow."""
        if not self._started:
            return 0
        self.remove_workflow_jobs(workflow.id)
        if not workflow.is_active or workflow.is_archived:
            return 0

        nodes = (workflow.definition or {}).get("nodes", [])
        added = 0
        for node in nodes:
            if node.get("disabled"):
                continue
            ntype = node.get("type")
            nid = node.get("id", "trigger")
            cfg = node.get("config") or {}
            job_id = f"wf:{workflow.id}:{nid}"

            if ntype == "trigger.cron":
                expr = str(cfg.get("cron", "")).strip()
                tz = str(cfg.get("timezone", "UTC") or "UTC")
                if not expr:
                    continue
                try:
                    trigger = CronTrigger.from_crontab(expr, timezone=tz)
                    self._scheduler.add_job(
                        self._trigger_scheduled_run,
                        trigger=trigger,
                        id=job_id,
                        name=f"{workflow.name} (cron)",
                        args=[workflow.id, "cron"],
                        replace_existing=True,
                        coalesce=True,
                        max_instances=1,
                    )
                    added += 1
                except Exception as exc:
                    logger.warning("Skipping invalid cron '%s' on workflow %s: %s", expr, workflow.id, exc)

            elif ntype == "trigger.interval":
                try:
                    seconds = max(float(cfg.get("seconds", 60)), 5.0)
                    trigger = IntervalTrigger(seconds=seconds)
                    self._scheduler.add_job(
                        self._trigger_scheduled_run,
                        trigger=trigger,
                        id=job_id,
                        name=f"{workflow.name} (interval)",
                        args=[workflow.id, "interval"],
                        replace_existing=True,
                        coalesce=True,
                        max_instances=1,
                    )
                    added += 1
                except Exception as exc:
                    logger.warning("Skipping invalid interval on workflow %s: %s", workflow.id, exc)

        return added

    async def sync_all_workflows(self) -> int:
        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(Workflow).where(Workflow.is_active.is_(True), Workflow.is_archived.is_(False))
            )
            total = 0
            for wf in result.scalars().all():
                total += self.sync_workflow(wf)
            return total


_scheduler_instance: WorkflowScheduler | None = None


def get_scheduler() -> WorkflowScheduler:
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = WorkflowScheduler()
    return _scheduler_instance
