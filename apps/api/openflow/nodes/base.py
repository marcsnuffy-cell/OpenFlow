"""Base abstractions for OpenFlow workflow nodes and extensions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field


class NodeField(BaseModel):
    """Schema describing a single configuration field rendered in the Studio inspector."""

    name: str
    label: str
    type: Literal[
        "string",
        "text",
        "number",
        "boolean",
        "select",
        "json",
        "credential",
        "expression",
        "password",
    ] = "string"
    required: bool = False
    default: Any = None
    placeholder: str = ""
    description: str = ""
    options: list[str] = Field(default_factory=list)


class NodePort(BaseModel):
    id: str
    label: str


class NodeSpec(BaseModel):
    """Declarative metadata for a registered node type."""

    type: str
    name: str
    category: Literal["trigger", "logic", "data", "network", "productivity", "file", "ai", "extension"]
    description: str
    icon: str = "Box"
    color: str = "#A78BFA"
    inputs: list[NodePort] = Field(default_factory=lambda: [NodePort(id="in", label="In")])
    outputs: list[NodePort] = Field(default_factory=lambda: [NodePort(id="out", label="Out")])
    fields: list[NodeField] = Field(default_factory=list)
    credential_provider: str | None = None
    permissions: list[str] = Field(default_factory=list)
    raw_fields: list[str] = Field(default_factory=list)
    is_optional: bool = False
    source: str = "builtin"
    version: str = "0.1.0"


@dataclass
class NodeContext:
    """Runtime execution context passed to every node."""

    execution_id: str
    workflow_id: str
    node_id: str
    config: dict[str, Any]
    input_data: dict[str, Any]
    variables: dict[str, Any]
    node_outputs: dict[str, Any]
    trigger_payload: dict[str, Any]
    get_credential: Callable[[str], Awaitable[dict[str, str]]]
    log: Callable[[str], None]
    set_variable: Callable[[str, Any], None]


@dataclass
class NodeResult:
    """Structured result emitted by a node execution."""

    output: dict[str, Any] = field(default_factory=dict)
    active_handles: list[str] | None = None
    stop_workflow: bool = False
    webhook_response: dict[str, Any] | None = None


class BaseNode(ABC):
    """Abstract base class implemented by all built-in and extension nodes."""

    spec: NodeSpec

    @abstractmethod
    async def execute(self, ctx: NodeContext) -> NodeResult:
        """Run the node with resolved config and return structured output."""
