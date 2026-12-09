"""Independent async DAG workflow execution engine with retries, timeouts, parallelism, cancellation, and recovery."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.config import get_settings
from openflow.database import get_session_factory
from openflow.expressions import resolve_templates
from openflow.models import Credential, Execution, ExecutionStep, Notification, Variable, Workflow
from openflow.nodes.base import NodeContext, NodeResult
from openflow.nodes.registry import get_registry
from openflow.schemas import WorkflowDefinition, WorkflowNode, WorkflowSettings
from openflow.validator import validate_workflow_definition
from openflow.vault import get_vault, redact_value


class ExecutionValidationError(ValueError):
    """Raised when an invalid workflow is submitted for execution."""


class WorkflowEngine:
    """Executes validated workflows independently of the frontend."""

    def __init__(self) -> None:
        self._semaphore: asyncio.Semaphore | None = None
        self._active_tasks: dict[str, asyncio.Task[Any]] = {}
        self._cancelled_ids: set[str] = set()

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(get_settings().max_concurrent_executions)
        return self._semaphore

    async def recover_interrupted_executions(self) -> int:
        """Mark leftover running/queued executions from an unexpected crash as interrupted."""
        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(Execution).where(Execution.status.in_(["running", "queued"]))
            )
            stale = list(result.scalars().all())
            now = datetime.now(UTC)
            for ex in stale:
                ex.status = "interrupted"
                ex.finished_at = now
                ex.error_message = (
                    "Execution was interrupted by an unexpected process shutdown. "
                    "Inspect previous steps and retry manually if safe."
                )
                session.add(
                    Notification(
                        level="warning",
                        title=f"Interrupted workflow recovered: {ex.workflow_name or ex.workflow_id}",
                        message=ex.error_message,
                        workflow_id=ex.workflow_id,
                        execution_id=ex.id,
                    )
                )
            await session.commit()
            return len(stale)

    async def prune_old_executions(self, session: AsyncSession, max_records: int | None = None) -> int:
        """Keep execution history bounded to avoid unbounded SQLite growth."""
        limit = max_records or get_settings().max_history_records
        ids_result = await session.execute(
            select(Execution.id).order_by(Execution.started_at.desc()).offset(limit)
        )
        old_ids = [row[0] for row in ids_result.all()]
        if not old_ids:
            return 0
        await session.execute(delete(Execution).where(Execution.id.in_(old_ids)))
        await session.commit()
        return len(old_ids)

    def cancel_execution(self, execution_id: str) -> bool:
        """Request cancellation of a currently active execution."""
        self._cancelled_ids.add(execution_id)
        task = self._active_tasks.get(execution_id)
        if task and not task.done():
            task.cancel()
            return True
        return False

    async def _load_variables(
        self, session: AsyncSession, workflow_id: str
    ) -> tuple[dict[str, Any], set[str]]:
        result = await session.execute(
            select(Variable).where(
                (Variable.scope == "global")
                | ((Variable.scope == "workflow") & (Variable.workflow_id == workflow_id))
            )
        )
        variables: dict[str, Any] = {}
        secrets_set: set[str] = set()
        rows = list(result.scalars().all())
        # Global first, then workflow-scoped overrides
        for row in sorted(rows, key=lambda r: 0 if r.scope == "global" else 1):
            variables[row.key] = row.value
            if row.is_secret and row.value:
                secrets_set.add(row.value)
        return variables, secrets_set

    async def _resolve_credential(
        self, session: AsyncSession, cred_name: str, secrets_tracker: set[str]
    ) -> dict[str, str]:
        result = await session.execute(select(Credential).where(Credential.name == cred_name))
        cred = result.scalar_one_or_none()
        if cred is None:
            raise KeyError(f"Credential '{cred_name}' not found in vault.")
        decrypted = get_vault().decrypt_secrets(cred.encrypted_payload)
        for val in decrypted.values():
            if val:
                secrets_tracker.add(val)
        return decrypted

    async def test_single_node(
        self,
        node: WorkflowNode,
        input_data: dict[str, Any],
        extra_variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute one node in isolation for Studio testing."""
        registry = get_registry()
        impl = registry.get(node.type)
        if impl is None:
            raise ValueError(f"Unknown node type '{node.type}'.")

        factory = get_session_factory()
        async with factory() as session:
            secrets_tracker: set[str] = set()
            variables: dict[str, Any] = {}
            res = await session.execute(select(Variable).where(Variable.scope == "global"))
            for row in res.scalars().all():
                variables[row.key] = row.value
                if row.is_secret and row.value:
                    secrets_tracker.add(row.value)
            if extra_variables:
                variables.update(extra_variables)

            logs: list[str] = []
            expr_context = {
                "$input": input_data,
                "$vars": variables,
                "$nodes": {},
                "$trigger": input_data,
            }
            raw_field_names = set(impl.spec.raw_fields)
            resolved_config = {
                k: (v if k in raw_field_names else resolve_templates(v, expr_context))
                for k, v in node.config.items()
            }

            async def _get_cred(name: str) -> dict[str, str]:
                return await self._resolve_credential(session, name, secrets_tracker)

            ctx = NodeContext(
                execution_id="test-run",
                workflow_id="test-workflow",
                node_id=node.id,
                config=resolved_config,
                input_data=input_data,
                variables=variables,
                node_outputs={},
                trigger_payload=input_data,
                get_credential=_get_cred,
                log=lambda msg: logs.append(msg),
                set_variable=lambda k, v: variables.__setitem__(k, v),
            )
            t0 = time.perf_counter()
            timeout = node.timeout_seconds or get_settings().default_node_timeout_seconds
            node_result = await asyncio.wait_for(impl.execute(ctx), timeout=timeout)
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            return {
                "status": "succeeded",
                "duration_ms": duration_ms,
                "output": redact_value(node_result.output, secrets_tracker),
                "active_handles": node_result.active_handles,
                "logs": redact_value(logs, secrets_tracker),
            }

    async def execute_workflow(
        self,
        workflow_id: str,
        *,
        trigger_type: str = "manual",
        trigger_payload: dict[str, Any] | None = None,
        retried_from_id: str | None = None,
    ) -> tuple[Execution, dict[str, Any] | None]:
        """Run a saved workflow to completion and persist execution & step logs."""
        factory = get_session_factory()
        async with factory() as session:
            workflow = await session.get(Workflow, workflow_id)
            if workflow is None:
                raise KeyError(f"Workflow '{workflow_id}' not found.")

            validation = validate_workflow_definition(
                workflow.definition, schema_version=workflow.schema_version
            )
            if not validation.valid:
                msg = "; ".join(i.message for i in validation.issues if i.level == "error")
                raise ExecutionValidationError(f"Workflow validation failed: {msg}")

            wf_def = WorkflowDefinition.model_validate(workflow.definition)
            wf_settings = WorkflowSettings.model_validate(workflow.settings or {})

            execution = Execution(
                workflow_id=workflow.id,
                workflow_name=workflow.name,
                trigger_type=trigger_type,
                status="queued",
                trigger_payload=trigger_payload or {},
                retried_from_id=retried_from_id,
            )
            session.add(execution)
            await session.commit()
            await session.refresh(execution)
            execution_id = execution.id

        task = asyncio.current_task()
        if task is not None:
            self._active_tasks[execution_id] = task

        webhook_response: dict[str, Any] | None = None
        try:
            async with self._get_semaphore():
                webhook_response = await asyncio.wait_for(
                    self._run_graph(execution_id, workflow_id, wf_def, wf_settings, trigger_payload or {}),
                    timeout=wf_settings.timeout_seconds,
                )
        except asyncio.CancelledError:
            await self._finalize_execution(
                execution_id,
                status="cancelled",
                error_message="Execution cancelled by user.",
                notify_failure=False,
                workflow_id=workflow_id,
            )
        except TimeoutError:
            await self._finalize_execution(
                execution_id,
                status="failed",
                error_message=f"Workflow exceeded timeout of {wf_settings.timeout_seconds}s.",
                notify_failure=wf_settings.notify_on_failure,
                workflow_id=workflow_id,
            )
        except Exception as exc:
            await self._finalize_execution(
                execution_id,
                status="failed",
                error_message=str(exc),
                notify_failure=wf_settings.notify_on_failure,
                workflow_id=workflow_id,
            )
        finally:
            self._active_tasks.pop(execution_id, None)
            self._cancelled_ids.discard(execution_id)

        async with factory() as session:
            final_exec = await session.get(Execution, execution_id)
            assert final_exec is not None
            await self.prune_old_executions(session)
            return final_exec, webhook_response

    async def _finalize_execution(
        self,
        execution_id: str,
        *,
        status: str,
        error_message: str | None = None,
        output_summary: dict[str, Any] | None = None,
        notify_failure: bool = False,
        notify_success: bool = False,
        workflow_id: str | None = None,
        secrets_tracker: set[str] | None = None,
    ) -> None:
        factory = get_session_factory()
        async with factory() as session:
            ex = await session.get(Execution, execution_id)
            if ex is None:
                return
            now = datetime.now(UTC)
            started = ex.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=UTC)
            ex.status = status
            ex.finished_at = now
            ex.duration_ms = round((now - started).total_seconds() * 1000.0, 2)
            masked_err = redact_value(error_message, secrets_tracker or set()) if error_message else None
            ex.error_message = masked_err
            if output_summary is not None:
                ex.output_summary = redact_value(output_summary, secrets_tracker or set())

            if status == "failed" and notify_failure:
                session.add(
                    Notification(
                        level="error",
                        title=f"Workflow failed: {ex.workflow_name}",
                        message=masked_err or "Execution failed.",
                        workflow_id=workflow_id or ex.workflow_id,
                        execution_id=ex.id,
                    )
                )
            elif status == "succeeded" and notify_success:
                session.add(
                    Notification(
                        level="success",
                        title=f"Workflow succeeded: {ex.workflow_name}",
                        message=f"Completed in {ex.duration_ms:.0f} ms.",
                        workflow_id=workflow_id or ex.workflow_id,
                        execution_id=ex.id,
                    )
                )
            await session.commit()

    async def _run_graph(
        self,
        execution_id: str,
        workflow_id: str,
        wf_def: WorkflowDefinition,
        wf_settings: WorkflowSettings,
        trigger_payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        factory = get_session_factory()
        registry = get_registry()

        async with factory() as session:
            ex = await session.get(Execution, execution_id)
            if ex is None:
                return None
            ex.status = "running"
            await session.commit()
            variables, secrets_tracker = await self._load_variables(session, workflow_id)

        nodes_by_id: dict[str, WorkflowNode] = {n.id: n for n in wf_def.nodes}
        outgoing: dict[str, list[Any]] = defaultdict(list)
        incoming: dict[str, list[Any]] = defaultdict(list)
        for edge in wf_def.edges:
            outgoing[edge.source].append(edge)
            incoming[edge.target].append(edge)

        node_outputs: dict[str, Any] = {}
        node_status: dict[str, str] = {}
        edge_active: dict[str, bool] = {}  # edge.id -> True if activated, False if pruned
        error_payloads: dict[str, dict[str, Any]] = {}
        webhook_response: dict[str, Any] | None = None
        stop_requested = False

        # Find initial root nodes (no incoming edges)
        pending: set[str] = set(nodes_by_id.keys())
        executed_count = 0
        step_seq = 0

        async def _execute_one_node(node: WorkflowNode) -> tuple[str, NodeResult | None, str | None]:
            nonlocal step_seq
            if execution_id in self._cancelled_ids:
                raise asyncio.CancelledError()

            # Build node input from active incoming edges
            active_in_edges = [e for e in incoming[node.id] if edge_active.get(e.id) is True]
            if node.id in error_payloads:
                node_input = error_payloads[node.id]
            elif not active_in_edges:
                node_input = dict(trigger_payload)
            elif len(active_in_edges) == 1:
                src_out = node_outputs.get(active_in_edges[0].source, {})
                node_input = src_out if isinstance(src_out, dict) else {"value": src_out}
            else:
                merged: dict[str, Any] = {}
                for e in active_in_edges:
                    merged[e.source] = node_outputs.get(e.source, {})
                node_input = merged

            if node.disabled:
                node_outputs[node.id] = node_input
                return node.id, NodeResult(output=node_input), None

            impl = registry.get(node.type)
            if impl is None:
                return node.id, None, f"Unknown node type '{node.type}'."

            max_retries = max(node.retry_count, wf_settings.max_retries)
            timeout_sec = node.timeout_seconds or get_settings().default_node_timeout_seconds
            last_error: str | None = None

            for attempt in range(1, max_retries + 2):
                if execution_id in self._cancelled_ids:
                    raise asyncio.CancelledError()

                step_seq += 1
                my_seq = step_seq
                step_started = datetime.now(UTC)
                t0 = time.perf_counter()
                logs: list[str] = []

                async with factory() as step_session:
                    try:
                        expr_ctx = {
                            "$input": node_input,
                            "$vars": variables,
                            "$nodes": node_outputs,
                            "$trigger": trigger_payload,
                        }
                        raw_field_names = set(impl.spec.raw_fields)
                        resolved_config = {
                            k: (v if k in raw_field_names else resolve_templates(v, expr_ctx))
                            for k, v in node.config.items()
                        }

                        async def _get_cred(
                            name: str, s: AsyncSession = step_session
                        ) -> dict[str, str]:
                            return await self._resolve_credential(s, name, secrets_tracker)

                        ctx = NodeContext(
                            execution_id=execution_id,
                            workflow_id=workflow_id,
                            node_id=node.id,
                            config=resolved_config,
                            input_data=node_input,
                            variables=variables,
                            node_outputs=node_outputs,
                            trigger_payload=trigger_payload,
                            get_credential=_get_cred,
                            log=lambda msg, lg=logs: lg.append(str(msg)),
                            set_variable=lambda k, v: variables.__setitem__(k, v),
                        )

                        res = await asyncio.wait_for(impl.execute(ctx), timeout=timeout_sec)
                        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        step_session.add(
                            ExecutionStep(
                                execution_id=execution_id,
                                sequence=my_seq,
                                node_id=node.id,
                                node_type=node.type,
                                node_label=node.label or impl.spec.name,
                                status="succeeded",
                                attempt=attempt,
                                input_data=redact_value(node_input, secrets_tracker),
                                output_data=redact_value(res.output, secrets_tracker),
                                logs=redact_value(logs, secrets_tracker),
                                duration_ms=duration_ms,
                                started_at=step_started,
                                finished_at=datetime.now(UTC),
                            )
                        )
                        await step_session.commit()
                        return node.id, res, None

                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        last_error = f"{type(exc).__name__}: {exc}"
                        step_session.add(
                            ExecutionStep(
                                execution_id=execution_id,
                                sequence=my_seq,
                                node_id=node.id,
                                node_type=node.type,
                                node_label=node.label or impl.spec.name,
                                status="retrying" if attempt <= max_retries else "failed",
                                attempt=attempt,
                                input_data=redact_value(node_input, secrets_tracker),
                                error_message=redact_value(last_error, secrets_tracker),
                                logs=redact_value(logs, secrets_tracker),
                                duration_ms=duration_ms,
                                started_at=step_started,
                                finished_at=datetime.now(UTC),
                            )
                        )
                        await step_session.commit()

                        if attempt <= max_retries:
                            backoff = node.retry_backoff_seconds * (2 ** (attempt - 1))
                            await asyncio.sleep(min(backoff, 60.0))

            return node.id, None, last_error or "Unknown node execution error."

        while pending and not stop_requested:
            ready_to_run: list[WorkflowNode] = []
            to_skip: list[str] = []

            for nid in list(pending):
                in_edges = incoming[nid]
                if not in_edges:
                    ready_to_run.append(nodes_by_id[nid])
                    continue

                # Check if all incoming edges have been decided (True or False)
                if all(e.id in edge_active for e in in_edges):
                    if any(edge_active[e.id] for e in in_edges):
                        ready_to_run.append(nodes_by_id[nid])
                    else:
                        to_skip.append(nid)

            for nid in to_skip:
                pending.discard(nid)
                node_status[nid] = "skipped"
                for out_e in outgoing[nid]:
                    edge_active[out_e.id] = False

            if not ready_to_run:
                if to_skip:
                    continue
                break

            for n in ready_to_run:
                pending.discard(n.id)

            # Run ready nodes concurrently (parallel branches)
            batch_results = await asyncio.gather(
                *[_execute_one_node(n) for n in ready_to_run],
                return_exceptions=False,
            )

            for nid, res, err in batch_results:
                executed_count += 1
                if err is not None:
                    node_status[nid] = "failed"
                    # Check if an error handler edge is wired from this node
                    error_edges = [
                        e
                        for e in outgoing[nid]
                        if e.source_handle == "error"
                        or nodes_by_id[e.target].type == "logic.error_handler"
                    ]
                    if error_edges:
                        for e in outgoing[nid]:
                            if e in error_edges:
                                edge_active[e.id] = True
                                error_payloads[e.target] = {
                                    "failed_node_id": nid,
                                    "error": err,
                                }
                            else:
                                edge_active[e.id] = False
                        continue
                    raise RuntimeError(f"Node '{nid}' failed: {err}")

                assert res is not None
                node_status[nid] = "succeeded"
                node_outputs[nid] = res.output
                if res.webhook_response is not None:
                    webhook_response = res.webhook_response
                if res.stop_workflow:
                    stop_requested = True
                    for e in outgoing[nid]:
                        edge_active[e.id] = False
                    continue

                # Determine which outgoing edges are activated
                for e in outgoing[nid]:
                    if e.source_handle == "error" or nodes_by_id[e.target].type == "logic.error_handler":
                        edge_active[e.id] = False
                    elif res.active_handles is None:
                        edge_active[e.id] = True
                    else:
                        handle = e.source_handle or "out"
                        edge_active[e.id] = handle in res.active_handles

        summary = {
            "executed_nodes": executed_count,
            "node_statuses": node_status,
            "last_outputs": {
                k: v for k, v in list(node_outputs.items())[-3:]
            },
        }
        await self._finalize_execution(
            execution_id,
            status="succeeded",
            output_summary=summary,
            notify_success=wf_settings.notify_on_success,
            workflow_id=workflow_id,
            secrets_tracker=secrets_tracker,
        )
        return webhook_response


_engine_instance: WorkflowEngine | None = None


def get_workflow_engine() -> WorkflowEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = WorkflowEngine()
    return _engine_instance
