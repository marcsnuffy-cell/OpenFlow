import type {
  Credential,
  Execution,
  ExecutionListResponse,
  ExtensionItem,
  NodeSpec,
  NotificationItem,
  SystemOverview,
  ValidationResult,
  Variable,
  Workflow,
  WorkflowDefinition,
  WorkflowListResponse,
  WorkflowNodeDef,
  WorkflowTemplate,
} from '../types/openflow';

const API_BASE = '';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('openflow_token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || JSON.stringify(errBody);
    } catch {
      detail = res.statusText || detail;
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  // System & Overview
  getHealth: () => request<Record<string, any>>('/api/health'),
  getOverview: () => request<SystemOverview>('/api/system/overview'),
  getSettings: () => request<{ preferences: Record<string, any>; runtime: Record<string, any> }>('/api/settings'),
  updateSettings: (payload: Record<string, any>) =>
    request<{ preferences: Record<string, any> }>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  exportBackup: () => request<Record<string, any>>('/api/backup/export'),
  createSqliteBackup: () => request<{ backup_file: string }>('/api/backup/sqlite', { method: 'POST' }),

  // Workflows
  listWorkflows: (params: Record<string, string | number | boolean | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<WorkflowListResponse>(`/api/workflows${suffix}`);
  },
  getWorkflow: (id: string) => request<Workflow>(`/api/workflows/${id}`),
  createWorkflow: (payload: Partial<Workflow>) =>
    request<Workflow>('/api/workflows', { method: 'POST', body: JSON.stringify(payload) }),
  updateWorkflow: (id: string, payload: Partial<Workflow>) =>
    request<Workflow>(`/api/workflows/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteWorkflow: (id: string) => request<void>(`/api/workflows/${id}`, { method: 'DELETE' }),
  duplicateWorkflow: (id: string) =>
    request<Workflow>(`/api/workflows/${id}/duplicate`, { method: 'POST' }),
  bulkWorkflows: (ids: string[], action: string) =>
    request<{ action: string; affected: number }>('/api/workflows/bulk', {
      method: 'POST',
      body: JSON.stringify({ ids, action }),
    }),
  validateWorkflow: (definition: WorkflowDefinition) =>
    request<ValidationResult>('/api/workflows/validate', {
      method: 'POST',
      body: JSON.stringify(definition),
    }),
  executeWorkflow: (id: string, payload: Record<string, any> = {}) =>
    request<Execution>(`/api/workflows/${id}/execute`, {
      method: 'POST',
      body: JSON.stringify({ payload }),
    }),
  testNode: (node: WorkflowNodeDef, input_data: Record<string, any> = {}) =>
    request<Record<string, any>>('/api/workflows/test-node', {
      method: 'POST',
      body: JSON.stringify({ node, input_data }),
    }),
  exportWorkflow: (id: string) => request<Record<string, any>>(`/api/workflows/${id}/export`),
  importWorkflow: (payload: Record<string, any>) =>
    request<Workflow>('/api/workflows/import', { method: 'POST', body: JSON.stringify(payload) }),

  // Executions
  listExecutions: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<ExecutionListResponse>(`/api/executions${suffix}`);
  },
  getExecution: (id: string) => request<Execution>(`/api/executions/${id}`),
  retryExecution: (id: string) => request<Execution>(`/api/executions/${id}/retry`, { method: 'POST' }),
  cancelExecution: (id: string) =>
    request<Record<string, any>>(`/api/executions/${id}/cancel`, { method: 'POST' }),
  deleteExecution: (id: string) => request<void>(`/api/executions/${id}`, { method: 'DELETE' }),
  pruneExecutions: (keep: number) =>
    request<{ deleted: number }>(`/api/executions/prune?keep=${keep}`, { method: 'POST' }),

  // Nodes & Integrations
  listNodes: () => request<{ total: number; items: NodeSpec[] }>('/api/nodes'),
  listIntegrations: () =>
    request<{ total_nodes: number; categories: Array<{ category: string; count: number; nodes: any[] }> }>(
      '/api/integrations',
    ),

  // Templates
  listTemplates: (search = '') =>
    request<{ total: number; items: WorkflowTemplate[] }>(
      `/api/templates${search ? `?search=${encodeURIComponent(search)}` : ''}`,
    ),
  importTemplate: (id: string) =>
    request<Workflow>(`/api/templates/${id}/import`, { method: 'POST' }),

  // Credentials
  listCredentials: () => request<Credential[]>('/api/credentials'),
  createCredential: (payload: {
    name: string;
    provider: string;
    description: string;
    secrets: Record<string, string>;
  }) => request<Credential>('/api/credentials', { method: 'POST', body: JSON.stringify(payload) }),
  updateCredential: (id: string, payload: Record<string, any>) =>
    request<Credential>(`/api/credentials/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteCredential: (id: string) => request<void>(`/api/credentials/${id}`, { method: 'DELETE' }),

  // Variables
  listVariables: (scope = '') =>
    request<Variable[]>(`/api/variables${scope ? `?scope=${encodeURIComponent(scope)}` : ''}`),
  createVariable: (payload: {
    key: string;
    value: string;
    scope: 'global' | 'workflow';
    workflow_id?: string | null;
    description: string;
    is_secret: boolean;
  }) => request<Variable>('/api/variables', { method: 'POST', body: JSON.stringify(payload) }),
  updateVariable: (id: string, payload: Record<string, any>) =>
    request<Variable>(`/api/variables/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteVariable: (id: string) => request<void>(`/api/variables/${id}`, { method: 'DELETE' }),

  // Extensions
  listExtensions: () =>
    request<{ enabled: boolean; extensions_dir: string; total: number; items: ExtensionItem[] }>(
      '/api/extensions',
    ),
  reloadExtensions: () => request<Record<string, any>>('/api/extensions/reload', { method: 'POST' }),

  // Notifications
  listNotifications: () => request<NotificationItem[]>('/api/notifications'),
  markNotificationRead: (id: string) =>
    request<NotificationItem>(`/api/notifications/${id}/read`, { method: 'POST' }),
  markAllNotificationsRead: () =>
    request<{ ok: boolean }>('/api/notifications/read-all', { method: 'POST' }),
  clearNotifications: () => request<void>('/api/notifications', { method: 'DELETE' }),
};
