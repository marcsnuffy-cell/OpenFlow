"""Logic nodes: If/Else, Switch, Filter, Merge, Delay, Loop, Transform, Stop, Error Handler."""

from __future__ import annotations

import asyncio
from typing import Any

from openflow.expressions import evaluate_expression, resolve_templates
from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodePort, NodeResult, NodeSpec


def _compare_values(left: Any, op: str, right: Any) -> bool:
    if op == "equals":
        return str(left) == str(right) or left == right
    if op == "not_equals":
        return not (str(left) == str(right) or left == right)
    if op == "contains":
        return str(right) in str(left)
    if op == "not_contains":
        return str(right) not in str(left)
    if op == "gt":
        return float(left) > float(right)
    if op == "gte":
        return float(left) >= float(right)
    if op == "lt":
        return float(left) < float(right)
    if op == "lte":
        return float(left) <= float(right)
    if op == "is_empty":
        return left in (None, "", [], {})
    if op == "is_not_empty":
        return left not in (None, "", [], {})
    if op == "is_truthy":
        return bool(left)
    raise ValueError(f"Unsupported comparison operator '{op}'.")


class IfElseNode(BaseNode):
    spec = NodeSpec(
        type="logic.if_else",
        name="If / Else",
        category="logic",
        description="Routes execution along the 'true' or 'false' branch based on a condition.",
        icon="GitBranch",
        color="#60A5FA",
        outputs=[NodePort(id="true", label="True"), NodePort(id="false", label="False")],
        fields=[
            NodeField(
                name="left",
                label="Left Value / Expression",
                type="expression",
                required=True,
                placeholder="{{ $input.status }}",
            ),
            NodeField(
                name="operator",
                label="Operator",
                type="select",
                default="equals",
                options=[
                    "equals",
                    "not_equals",
                    "contains",
                    "not_contains",
                    "gt",
                    "gte",
                    "lt",
                    "lte",
                    "is_empty",
                    "is_not_empty",
                    "is_truthy",
                ],
            ),
            NodeField(
                name="right",
                label="Right Value",
                type="expression",
                default="",
                placeholder="200",
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        left = ctx.config.get("left")
        op = str(ctx.config.get("operator", "equals"))
        right = ctx.config.get("right")
        matched = _compare_values(left, op, right)
        branch = "true" if matched else "false"
        ctx.log(f"Condition evaluated to {matched} -> routing to '{branch}'.")
        return NodeResult(
            output={"matched": matched, "branch": branch, "input": ctx.input_data},
            active_handles=[branch],
        )


class SwitchNode(BaseNode):
    spec = NodeSpec(
        type="logic.switch",
        name="Switch",
        category="logic",
        description="Routes execution to matching case output ('case_1', 'case_2', 'case_3', or 'default').",
        icon="Split",
        color="#60A5FA",
        outputs=[
            NodePort(id="case_1", label="Case 1"),
            NodePort(id="case_2", label="Case 2"),
            NodePort(id="case_3", label="Case 3"),
            NodePort(id="default", label="Default"),
        ],
        fields=[
            NodeField(name="value", label="Value to Match", type="expression", required=True),
            NodeField(name="case_1", label="Case 1 Value", type="string", default=""),
            NodeField(name="case_2", label="Case 2 Value", type="string", default=""),
            NodeField(name="case_3", label="Case 3 Value", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        val = str(ctx.config.get("value", ""))
        chosen = "default"
        for handle in ("case_1", "case_2", "case_3"):
            target = str(ctx.config.get(handle, ""))
            if target and val == target:
                chosen = handle
                break
        ctx.log(f"Switch matched '{val}' -> '{chosen}'.")
        return NodeResult(
            output={"value": val, "matched_handle": chosen, "input": ctx.input_data},
            active_handles=[chosen],
        )


class FilterNode(BaseNode):
    spec = NodeSpec(
        type="logic.filter",
        name="Filter Items",
        category="logic",
        description="Filters a list of objects using a field and operator, outputting kept and dropped items.",
        icon="Filter",
        color="#60A5FA",
        fields=[
            NodeField(
                name="items",
                label="Items Array",
                type="expression",
                required=True,
                default="{{ $input.items }}",
            ),
            NodeField(name="field", label="Item Field", type="string", required=True, placeholder="status"),
            NodeField(
                name="operator",
                label="Operator",
                type="select",
                default="equals",
                options=["equals", "not_equals", "contains", "gt", "gte", "lt", "lte", "is_not_empty"],
            ),
            NodeField(name="value", label="Comparison Value", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        items = ctx.config.get("items")
        if not isinstance(items, list):
            items = []
        field_name = str(ctx.config.get("field", ""))
        op = str(ctx.config.get("operator", "equals"))
        expected = ctx.config.get("value", "")

        kept = []
        dropped = []
        for item in items:
            candidate = item.get(field_name) if isinstance(item, dict) else item
            if _compare_values(candidate, op, expected):
                kept.append(item)
            else:
                dropped.append(item)

        ctx.log(f"Filtered {len(items)} items -> {len(kept)} kept, {len(dropped)} dropped.")
        return NodeResult(output={"items": kept, "kept_count": len(kept), "dropped_count": len(dropped)})


class MergeNode(BaseNode):
    spec = NodeSpec(
        type="logic.merge",
        name="Merge Branches",
        category="logic",
        description="Combines outputs from multiple incoming branches into a single payload.",
        icon="Merge",
        color="#60A5FA",
        fields=[
            NodeField(
                name="mode",
                label="Merge Mode",
                type="select",
                default="merge_dict",
                options=["merge_dict", "collect_list"],
            )
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        mode = str(ctx.config.get("mode", "merge_dict"))
        if mode == "collect_list":
            merged = list(ctx.input_data.values()) if isinstance(ctx.input_data, dict) else [ctx.input_data]
            return NodeResult(output={"items": merged, "count": len(merged)})
        return NodeResult(output={"merged": ctx.input_data, **(ctx.input_data if isinstance(ctx.input_data, dict) else {})})


class DelayNode(BaseNode):
    spec = NodeSpec(
        type="logic.delay",
        name="Delay",
        category="logic",
        description="Pauses workflow branch execution for a specified number of seconds.",
        icon="Hourglass",
        color="#60A5FA",
        fields=[
            NodeField(
                name="seconds",
                label="Duration (seconds)",
                type="number",
                required=True,
                default=1,
                description="Maximum 300 seconds per delay node.",
            )
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        seconds = min(max(float(ctx.config.get("seconds", 1)), 0.0), 300.0)
        ctx.log(f"Waiting {seconds}s...")
        await asyncio.sleep(seconds)
        return NodeResult(output={"delayed_seconds": seconds, "passthrough": ctx.input_data})


class LoopNode(BaseNode):
    spec = NodeSpec(
        type="logic.loop",
        name="Loop / Map",
        category="logic",
        description="Safely iterates over an array with a hard iteration cap and applies a template or expression to each item.",
        icon="Repeat",
        color="#60A5FA",
        raw_fields=["item_expression"],
        fields=[
            NodeField(
                name="items",
                label="Items Array",
                type="expression",
                required=True,
                default="{{ $input.items }}",
            ),
            NodeField(
                name="item_expression",
                label="Item Transform Expression",
                type="string",
                default="{{ $item }}",
                description="Template evaluated per element with $item and $index available.",
            ),
            NodeField(
                name="max_iterations",
                label="Max Iterations",
                type="number",
                default=100,
                description="Safety cap to prevent runaway loops (max 5000).",
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        items = ctx.config.get("items")
        if not isinstance(items, list):
            raise ValueError("Loop node requires 'items' to evaluate to a list.")
        max_iter = min(max(int(ctx.config.get("max_iterations", 100)), 1), 5000)
        expr_template = ctx.config.get("item_expression", "{{ $item }}")
        results = []
        truncated = len(items) > max_iter

        for idx, item in enumerate(items[:max_iter]):
            loop_ctx = {
                "$item": item,
                "$index": idx,
                "$input": ctx.input_data,
                "$vars": ctx.variables,
                "$nodes": ctx.node_outputs,
            }
            if isinstance(expr_template, str):
                results.append(resolve_templates(expr_template, loop_ctx))
            else:
                results.append(item)

        ctx.log(f"Looped over {len(results)} items (truncated={truncated}).")
        return NodeResult(
            output={"results": results, "count": len(results), "truncated": truncated}
        )


class TransformNode(BaseNode):
    spec = NodeSpec(
        type="logic.transform",
        name="Transform Data",
        category="logic",
        description="Maps input data into a new JSON object using safe {{ expression }} templates.",
        icon="Shuffle",
        color="#60A5FA",
        fields=[
            NodeField(
                name="mapping",
                label="Output JSON Mapping",
                type="json",
                required=True,
                default={"summary": "{{ $input }}"},
                description="Object keys mapped to static values or {{ ... }} expressions.",
            )
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        mapping = ctx.config.get("mapping", {})
        if not isinstance(mapping, dict):
            raise ValueError("Transform mapping must be a JSON object.")
        ctx.log(f"Transformed payload with {len(mapping)} output keys.")
        return NodeResult(output=mapping)


class StopWorkflowNode(BaseNode):
    spec = NodeSpec(
        type="logic.stop",
        name="Stop Workflow",
        category="logic",
        description="Terminates workflow execution cleanly with a custom status message.",
        icon="OctagonX",
        color="#F87171",
        outputs=[],
        fields=[
            NodeField(name="reason", label="Stop Reason", type="string", default="Stopped cleanly"),
            NodeField(name="fail", label="Mark Execution Failed", type="boolean", default=False),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        reason = str(ctx.config.get("reason", "Stopped cleanly"))
        if ctx.config.get("fail"):
            raise RuntimeError(reason)
        ctx.log(f"Workflow stopped early: {reason}")
        return NodeResult(output={"stopped": True, "reason": reason}, stop_workflow=True)


class ErrorHandlerNode(BaseNode):
    spec = NodeSpec(
        type="logic.error_handler",
        name="Error Handler",
        category="logic",
        description="Captures upstream error context and emits a structured recovery payload.",
        icon="ShieldAlert",
        color="#FBBF24",
        fields=[
            NodeField(
                name="fallback_message",
                label="Fallback Message",
                type="string",
                default="Recovered from upstream failure",
            ),
            NodeField(
                name="expression",
                label="Recovery Expression (optional)",
                type="string",
                default="",
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        expr = str(ctx.config.get("expression", "")).strip()
        extra = None
        if expr:
            extra = evaluate_expression(
                expr,
                {
                    "$input": ctx.input_data,
                    "$vars": ctx.variables,
                    "$nodes": ctx.node_outputs,
                },
            )
        msg = str(ctx.config.get("fallback_message", "Recovered from upstream failure"))
        ctx.log(f"Error handler executed: {msg}")
        return NodeResult(
            output={
                "handled": True,
                "message": msg,
                "error_context": ctx.input_data,
                "recovery_value": extra,
            }
        )


LOGIC_NODES: list[BaseNode] = [
    IfElseNode(),
    SwitchNode(),
    FilterNode(),
    MergeNode(),
    DelayNode(),
    LoopNode(),
    TransformNode(),
    StopWorkflowNode(),
    ErrorHandlerNode(),
]
