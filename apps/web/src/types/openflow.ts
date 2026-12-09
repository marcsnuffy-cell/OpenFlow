export interface Position {
  x: number;
  y: number;
}

export interface WorkflowNodeDef {
  id: string;
  type: string;
  label: string;
  position: Position;
  config: Record<string, any>;
  group_id?: string | null;
  disabled?: boolean;
  retry_count?: number;
  retry_backoff_seconds?: number;
  timeout_seconds?: number | null;
}

export interface WorkflowEdgeDef {
  id: string;
  source: string;
  target: string;
  source_handle?: string | null;
  target_handle?: string | null;
  label?: string | null;
}

export interface WorkflowGroupDef {
  id: string;
  label: string;
  color: string;
}

export interface WorkflowDefinition {
  nodes: WorkflowNodeDef[];
  edges: WorkflowEdgeDef[];
  groups: WorkflowGroupDef[];
}

export interface WorkflowSettings {
  timeout_seconds: number;
  max_retries: number;
  notify_on_failure: boolean;
  notify_on_success: boolean;
}

export interface Workflow {
  id: string;
  name: string;
  description: string;
  schema_version: number;
  status: 'draft' | 'active' | 'paused' | string;
  is_active: boolean;
  is_archived: boolean;
  is_favorite: boolean;
  tags: string[];
  definition: WorkflowDefinition;
  settings: WorkflowSettings;
  webhook_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowListResponse {
  items: Workflow[];
  total: number;
  page: number;
  page_size: number;
}

export interface ValidationIssue {
  level: 'error' | 'warning';
  code: string;
  message: string;
  node_id?: string | null;
}

export interface ValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
}

export interface ExecutionStep {
  id: string;
  execution_id: string;
  node_id: string;
  node_type: string;
  node_label: string;
  status: string;
  attempt: number;
  input_data: Record<string, any> | null;
  output_data: Record<string, any> | null;
  error_message: string | null;
  logs: string[];
  duration_ms: number | null;
  started_at: string;
  finished_at: string | null;
}

export interface Execution {
  id: string;
  workflow_id: string;
  workflow_name: string;
  trigger_type: string;
  status: string;
  trigger_payload: Record<string, any>;
  output_summary: Record<string, any> | null;
  error_message: string | null;
  duration_ms: number | null;
  started_at: string;
  finished_at: string | null;
  retried_from_id: string | null;
  steps?: ExecutionStep[];
}

export interface ExecutionListResponse {
  items: Execution[];
  total: number;
  page: number;
  page_size: number;
}

export interface NodeFieldSpec {
  name: string;
  label: string;
  type: 'string' | 'text' | 'number' | 'boolean' | 'select' | 'json' | 'credential' | 'expression' | 'password';
  required: boolean;
  default: any;
  placeholder: string;
  description: string;
  options: string[];
}

export interface NodePortSpec {
  id: string;
  label: string;
}

export interface NodeSpec {
  type: string;
  name: string;
  category: 'trigger' | 'logic' | 'data' | 'network' | 'productivity' | 'file' | 'ai' | 'extension';
  description: string;
  icon: string;
  color: string;
  inputs: NodePortSpec[];
  outputs: NodePortSpec[];
  fields: NodeFieldSpec[];
  credential_provider: string | null;
  permissions: string[];
  is_optional: boolean;
  source: string;
  version: string;
}

export interface Credential {
  id: string;
  name: string;
  provider: string;
  description: string;
  field_keys: string[];
  created_at: string;
  updated_at: string;
}

export interface Variable {
  id: string;
  key: string;
  value: string;
  scope: 'global' | 'workflow';
  workflow_id: string | null;
  description: string;
  is_secret: boolean;
  created_at: string;
  updated_at: string;
}

export interface WorkflowTemplate {
  id: string;
  schema_version: number;
  name: string;
  category: string;
  description: string;
  tags: string[];
  required_credentials: string[];
  setup_instructions: string;
  example_input: Record<string, any>;
  expected_output: string;
  compatibility: string;
  definition: WorkflowDefinition;
}

export interface ExtensionItem {
  id: string;
  name: string;
  version: string;
  description: string;
  author: string;
  permissions: string[];
  node_types: string[];
  path: string;
  status: string;
  error: string | null;
  trust_warning: string;
  compatible_api: string;
}

export interface NotificationItem {
  id: string;
  level: 'info' | 'success' | 'warning' | 'error' | string;
  title: string;
  message: string;
  workflow_id: string | null;
  execution_id: string | null;
  is_read: boolean;
  created_at: string;
}

export interface SystemOverview {
  version: string;
  workflows: { total: number; active: number; archived: number };
  executions: {
    total: number;
    succeeded: number;
    failed: number;
    running: number;
    interrupted: number;
    cancelled: number;
  };
  credentials_count: number;
  variables_count: number;
  nodes_count: number;
  unread_notifications: number;
  scheduled_jobs: Array<{ id: string; name: string; next_run_time: string | null; trigger: string }>;
  recent_executions: Execution[];
  runtime: {
    rss_memory_mb: number;
    sqlite_journal_mode: string;
    vault_key_source: string;
    localhost_only: boolean;
  };
}
