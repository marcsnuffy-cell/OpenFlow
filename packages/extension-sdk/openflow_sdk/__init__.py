"""OpenFlow Extension SDK — public interfaces and testing helpers for custom nodes."""

from __future__ import annotations

import asyncio
from typing import Any

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodePort, NodeResult, NodeSpec

SDK_VERSION = "0.1.0"


def test_node_sync(
    node: BaseNode,
    config: dict[str, Any],
    input_data: dict[str, Any] | None = None,
    variables: dict[str, Any] | None = None,
    credentials: dict[str, dict[str, str]] | None = None,
) -> tuple[NodeResult, list[str]]:
    """Synchronous test harness for extension authors writing pytest unit tests."""
    logs: list[str] = []
    runtime_vars = dict(variables or {})
    creds = credentials or {}

    async def _get_cred(name: str) -> dict[str, str]:
        if name not in creds:
            raise KeyError(f"Mock credential '{name}' not provided.")
        return creds[name]

    ctx = NodeContext(
        execution_id="sdk-test",
        workflow_id="sdk-test-wf",
        node_id="sdk-test-node",
        config=config,
        input_data=input_data or {},
        variables=runtime_vars,
        node_outputs={},
        trigger_payload=input_data or {},
        get_credential=_get_cred,
        log=logs.append,
        set_variable=lambda k, v: runtime_vars.__setitem__(k, v),
    )
    result = asyncio.run(node.execute(ctx))
    return result, logs


__all__ = [
    "SDK_VERSION",
    "BaseNode",
    "NodeContext",
    "NodeField",
    "NodePort",
    "NodeResult",
    "NodeSpec",
    "test_node_sync",
]
