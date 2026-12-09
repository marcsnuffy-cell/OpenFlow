"""Trigger nodes: Manual, Cron Scheduler, Interval Scheduler, and Webhook."""

from __future__ import annotations

from datetime import UTC, datetime

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodePort, NodeResult, NodeSpec


class ManualTriggerNode(BaseNode):
    spec = NodeSpec(
        type="trigger.manual",
        name="Manual Trigger",
        category="trigger",
        description="Starts a workflow manually from the Studio, Workflows list, or REST API.",
        icon="Play",
        color="#A78BFA",
        inputs=[],
        outputs=[NodePort(id="out", label="Out")],
        fields=[
            NodeField(
                name="default_payload",
                label="Default Payload (JSON)",
                type="json",
                default={},
                description="Fallback payload used when no input is supplied at trigger time.",
            )
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        payload = ctx.trigger_payload or ctx.config.get("default_payload") or {}
        ctx.log("Manual trigger fired.")
        return NodeResult(
            output={
                "triggered_at": datetime.now(UTC).isoformat(),
                "trigger": "manual",
                "payload": payload,
                **(payload if isinstance(payload, dict) else {}),
            }
        )


class CronTriggerNode(BaseNode):
    spec = NodeSpec(
        type="trigger.cron",
        name="Cron Scheduler",
        category="trigger",
        description="Runs the workflow on a standard 5-field cron schedule when active.",
        icon="Clock",
        color="#A78BFA",
        inputs=[],
        outputs=[NodePort(id="out", label="Out")],
        fields=[
            NodeField(
                name="cron",
                label="Cron Expression",
                type="string",
                required=True,
                default="0 9 * * *",
                placeholder="*/15 * * * *",
                description="5-field cron schedule: minute hour day-of-month month day-of-week.",
            ),
            NodeField(
                name="timezone",
                label="Timezone",
                type="string",
                default="UTC",
                placeholder="UTC",
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        cron_expr = ctx.config.get("cron", "")
        ctx.log(f"Cron trigger fired for schedule '{cron_expr}'.")
        return NodeResult(
            output={
                "triggered_at": datetime.now(UTC).isoformat(),
                "trigger": "cron",
                "cron": cron_expr,
                "payload": ctx.trigger_payload or {},
            }
        )


class IntervalTriggerNode(BaseNode):
    spec = NodeSpec(
        type="trigger.interval",
        name="Interval Scheduler",
        category="trigger",
        description="Runs the workflow at a fixed interval in seconds when active.",
        icon="Timer",
        color="#A78BFA",
        inputs=[],
        outputs=[NodePort(id="out", label="Out")],
        fields=[
            NodeField(
                name="seconds",
                label="Interval (seconds)",
                type="number",
                required=True,
                default=300,
                description="Minimum 5 seconds.",
            )
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        seconds = float(ctx.config.get("seconds", 300))
        ctx.log(f"Interval trigger fired (every {seconds}s).")
        return NodeResult(
            output={
                "triggered_at": datetime.now(UTC).isoformat(),
                "trigger": "interval",
                "seconds": seconds,
                "payload": ctx.trigger_payload or {},
            }
        )


class WebhookTriggerNode(BaseNode):
    spec = NodeSpec(
        type="trigger.webhook",
        name="Webhook Trigger",
        category="trigger",
        description="Receives HTTP POST/GET requests at /api/webhooks/{path} with optional authentication.",
        icon="Webhook",
        color="#A78BFA",
        inputs=[],
        outputs=[NodePort(id="out", label="Out")],
        fields=[
            NodeField(
                name="path",
                label="Webhook Path",
                type="string",
                required=True,
                placeholder="my-hook",
                description="Unique slug exposed at /api/webhooks/<path>.",
            ),
            NodeField(
                name="auth_mode",
                label="Authentication",
                type="select",
                default="none",
                options=["none", "bearer", "hmac_sha256"],
                description="Optional request authentication using a secret credential.",
            ),
            NodeField(
                name="credential_name",
                label="Webhook Secret Credential",
                type="credential",
                required=False,
                description="Credential containing a 'secret' or 'token' key when auth is enabled.",
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        ctx.log(f"Webhook trigger invoked on path '/{ctx.config.get('path', '')}'.")
        payload = ctx.trigger_payload or {}
        return NodeResult(
            output={
                "triggered_at": datetime.now(UTC).isoformat(),
                "trigger": "webhook",
                "path": ctx.config.get("path", ""),
                "body": payload.get("body", payload),
                "headers": payload.get("headers", {}),
                "query": payload.get("query", {}),
                "method": payload.get("method", "POST"),
            }
        )


TRIGGER_NODES: list[BaseNode] = [
    ManualTriggerNode(),
    CronTriggerNode(),
    IntervalTriggerNode(),
    WebhookTriggerNode(),
]
