"""Pydantic v2 schemas for workflows, executions, credentials, variables, and API I/O."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CURRENT_SCHEMA_VERSION = 1


class Position(BaseModel):
    x: float = 0.0
    y: float = 0.0


class WorkflowNode(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    type: str = Field(min_length=1, max_length=120)
    label: str = Field(default="", max_length=200)
    position: Position = Field(default_factory=Position)
    config: dict[str, Any] = Field(default_factory=dict)
    group_id: str | None = None
    disabled: bool = False
    retry_count: int = Field(default=0, ge=0, le=10)
    retry_backoff_seconds: float = Field(default=1.0, ge=0.05, le=300.0)
    timeout_seconds: float | None = Field(default=None, gt=0.1, le=3600.0)


class WorkflowEdge(BaseModel):
    id: str = Field(min_length=1, max_length=160)
    source: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=120)
    source_handle: str | None = Field(default="out")
    target_handle: str | None = Field(default="in")
    label: str | None = None


class WorkflowGroup(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    label: str = Field(default="Group", max_length=120)
    color: str = Field(default="#30343D", max_length=32)


class WorkflowDefinition(BaseModel):
    nodes: list[WorkflowNode] = Field(default_factory=list)
    edges: list[WorkflowEdge] = Field(default_factory=list)
    groups: list[WorkflowGroup] = Field(default_factory=list)


class WorkflowSettings(BaseModel):
    timeout_seconds: float = Field(default=120.0, gt=0.5, le=7200.0)
    max_retries: int = Field(default=0, ge=0, le=5)
    notify_on_failure: bool = Field(default=True)
    notify_on_success: bool = Field(default=False)


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    schema_version: int = Field(default=CURRENT_SCHEMA_VERSION, ge=1)
    status: Literal["draft", "active", "paused"] = "draft"
    is_active: bool = False
    is_favorite: bool = False
    tags: list[str] = Field(default_factory=list)
    definition: WorkflowDefinition = Field(default_factory=WorkflowDefinition)
    settings: WorkflowSettings = Field(default_factory=WorkflowSettings)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["draft", "active", "paused"] | None = None
    is_active: bool | None = None
    is_archived: bool | None = None
    is_favorite: bool | None = None
    tags: list[str] | None = None
    definition: WorkflowDefinition | None = None
    settings: WorkflowSettings | None = None


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    schema_version: int
    status: str
    is_active: bool
    is_archived: bool
    is_favorite: bool
    tags: list[str]
    definition: dict[str, Any]
    settings: dict[str, Any]
    webhook_path: str | None
    created_at: datetime
    updated_at: datetime


class WorkflowListResponse(BaseModel):
    items: list[WorkflowResponse]
    total: int
    page: int
    page_size: int


class WorkflowExportPackage(BaseModel):
    schema_version: int = CURRENT_SCHEMA_VERSION
    exported_at: datetime
    name: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    definition: WorkflowDefinition
    settings: WorkflowSettings = Field(default_factory=WorkflowSettings)


class WorkflowImportRequest(BaseModel):
    schema_version: int = Field(default=CURRENT_SCHEMA_VERSION, ge=1)
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    definition: WorkflowDefinition
    settings: WorkflowSettings = Field(default_factory=WorkflowSettings)


class WorkflowBulkAction(BaseModel):
    ids: list[str] = Field(min_length=1)
    action: Literal["archive", "unarchive", "activate", "pause", "favorite", "unfavorite", "delete"]


class ValidationIssue(BaseModel):
    level: Literal["error", "warning"]
    code: str
    message: str
    node_id: str | None = None


class ValidationResult(BaseModel):
    valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)


class ExecuteWorkflowRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)


class TestNodeRequest(BaseModel):
    node: WorkflowNode
    input_data: dict[str, Any] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)


class ExecutionStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    execution_id: str
    node_id: str
    node_type: str
    node_label: str
    status: str
    attempt: int
    input_data: dict[str, Any] | None
    output_data: dict[str, Any] | None
    error_message: str | None
    logs: list[str]
    duration_ms: float | None
    started_at: datetime
    finished_at: datetime | None


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_id: str
    workflow_name: str
    trigger_type: str
    status: str
    trigger_payload: dict[str, Any]
    output_summary: dict[str, Any] | None
    error_message: str | None
    duration_ms: float | None
    started_at: datetime
    finished_at: datetime | None
    retried_from_id: str | None


class ExecutionDetailResponse(ExecutionResponse):
    steps: list[ExecutionStepResponse] = Field(default_factory=list)


class ExecutionListResponse(BaseModel):
    items: list[ExecutionResponse]
    total: int
    page: int
    page_size: int


class CredentialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    provider: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)
    secrets: dict[str, str] = Field(min_length=1)


class CredentialUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    provider: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    secrets: dict[str, str] | None = None


class CredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider: str
    description: str
    field_keys: list[str]
    created_at: datetime
    updated_at: datetime


class VariableCreate(BaseModel):
    key: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z_][A-Za-z0-9_.-]*$")
    value: str = Field(default="", max_length=20000)
    scope: Literal["global", "workflow"] = "global"
    workflow_id: str | None = None
    description: str = Field(default="", max_length=1000)
    is_secret: bool = False


class VariableUpdate(BaseModel):
    value: str | None = Field(default=None, max_length=20000)
    description: str | None = Field(default=None, max_length=1000)
    is_secret: bool | None = None


class VariableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    key: str
    value: str
    scope: str
    workflow_id: str | None
    description: str
    is_secret: bool
    created_at: datetime
    updated_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    level: str
    title: str
    message: str
    workflow_id: str | None
    execution_id: str | None
    is_read: bool
    created_at: datetime
