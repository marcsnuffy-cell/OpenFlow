import {
  addEdge,
  applyEdgeChanges,
  applyNodeChanges,
  type Connection,
  type Edge,
  type EdgeChange,
  type Node,
  type NodeChange,
} from '@xyflow/react';
import { create } from 'zustand';
import { autoLayoutGraph } from '../lib/layout';
import type {
  ExecutionStep,
  NodeSpec,
  ValidationIssue,
  WorkflowDefinition,
  WorkflowNodeDef,
} from '../types/openflow';

export interface StudioNodeData extends Record<string, unknown> {
  nodeType: string;
  label: string;
  config: Record<string, any>;
  disabled: boolean;
  retry_count: number;
  retry_backoff_seconds: number;
  timeout_seconds: number | null;
  group_id?: string | null;
  executionStatus?: string;
  hasError?: boolean;
}

interface Snapshot {
  nodes: Node<StudioNodeData>[];
  edges: Edge[];
}

interface StudioState {
  workflowId: string | null;
  workflowName: string;
  workflowDescription: string;
  workflowTags: string[];
  isActive: boolean;
  isDirty: boolean;
  nodes: Node<StudioNodeData>[];
  edges: Edge[];
  selectedNodeId: string | null;
  validationIssues: ValidationIssue[];
  stepResults: Record<string, ExecutionStep>;
  historyPast: Snapshot[];
  historyFuture: Snapshot[];
  clipboard: Node<StudioNodeData>[];

  loadWorkflowData: (params: {
    id: string | null;
    name: string;
    description: string;
    tags: string[];
    isActive: boolean;
    definition: WorkflowDefinition;
  }) => void;
  setMetadata: (patch: { name?: string; description?: string; tags?: string[]; isActive?: boolean }) => void;
  onNodesChange: (changes: NodeChange<Node<StudioNodeData>>[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  onConnect: (connection: Connection) => void;
  addNodeFromSpec: (spec: NodeSpec, position: { x: number; y: number }) => string;
  updateNodeData: (nodeId: string, patch: Partial<StudioNodeData>) => void;
  deleteSelected: () => void;
  duplicateSelected: () => void;
  copySelected: () => void;
  pasteClipboard: () => void;
  undo: () => void;
  redo: () => void;
  autoLayout: () => void;
  setSelectedNodeId: (id: string | null) => void;
  setValidationIssues: (issues: ValidationIssue[]) => void;
  setExecutionSteps: (steps: ExecutionStep[]) => void;
  clearExecutionOverlay: () => void;
  markClean: () => void;
  toDefinition: () => WorkflowDefinition;
}

function pushHistory(state: StudioState): Partial<StudioState> {
  const snapshot: Snapshot = {
    nodes: structuredClone(state.nodes),
    edges: structuredClone(state.edges),
  };
  return {
    historyPast: [...state.historyPast.slice(-39), snapshot],
    historyFuture: [],
    isDirty: true,
  };
}

export const useStudioStore = create<StudioState>((set, get) => ({
  workflowId: null,
  workflowName: 'Untitled Workflow',
  workflowDescription: '',
  workflowTags: [],
  isActive: false,
  isDirty: false,
  nodes: [],
  edges: [],
  selectedNodeId: null,
  validationIssues: [],
  stepResults: {},
  historyPast: [],
  historyFuture: [],
  clipboard: [],

  loadWorkflowData: ({ id, name, description, tags, isActive, definition }) => {
    const rfNodes: Node<StudioNodeData>[] = (definition.nodes || []).map((n) => ({
      id: n.id,
      type: 'studioNode',
      position: n.position || { x: 100, y: 100 },
      data: {
        nodeType: n.type,
        label: n.label || n.type,
        config: n.config || {},
        disabled: Boolean(n.disabled),
        retry_count: n.retry_count ?? 0,
        retry_backoff_seconds: n.retry_backoff_seconds ?? 1,
        timeout_seconds: n.timeout_seconds ?? null,
        group_id: n.group_id ?? null,
      },
    }));

    const rfEdges: Edge[] = (definition.edges || []).map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      sourceHandle: e.source_handle || 'out',
      targetHandle: e.target_handle || 'in',
      label: e.label || undefined,
      type: 'smoothstep',
    }));

    set({
      workflowId: id,
      workflowName: name,
      workflowDescription: description,
      workflowTags: tags,
      isActive,
      isDirty: false,
      nodes: rfNodes,
      edges: rfEdges,
      selectedNodeId: null,
      validationIssues: [],
      stepResults: {},
      historyPast: [],
      historyFuture: [],
    });
  },

  setMetadata: (patch) =>
    set((s) => ({
      workflowName: patch.name ?? s.workflowName,
      workflowDescription: patch.description ?? s.workflowDescription,
      workflowTags: patch.tags ?? s.workflowTags,
      isActive: patch.isActive ?? s.isActive,
      isDirty: true,
    })),

  onNodesChange: (changes) =>
    set((s) => ({
      nodes: applyNodeChanges(changes, s.nodes),
      isDirty: changes.some((c) => c.type !== 'select') ? true : s.isDirty,
    })),

  onEdgesChange: (changes) =>
    set((s) => ({
      edges: applyEdgeChanges(changes, s.edges),
      isDirty: changes.some((c) => c.type !== 'select') ? true : s.isDirty,
    })),

  onConnect: (connection) =>
    set((s) => {
      const hist = pushHistory(s);
      const edge: Edge = {
        ...connection,
        id: `e_${connection.source}_${connection.sourceHandle || 'out'}_${connection.target}_${Date.now()}`,
        type: 'smoothstep',
      } as Edge;
      return {
        ...hist,
        edges: addEdge(edge, s.edges),
      };
    }),

  addNodeFromSpec: (spec, position) => {
    const id = `${spec.type.replace(/[^a-z0-9]/gi, '_')}_${Math.random().toString(36).slice(2, 7)}`;
    const defaultConfig: Record<string, any> = {};
    for (const f of spec.fields) {
      if (f.default !== null && f.default !== undefined) {
        defaultConfig[f.name] = structuredClone(f.default);
      }
    }
    const newNode: Node<StudioNodeData> = {
      id,
      type: 'studioNode',
      position,
      data: {
        nodeType: spec.type,
        label: spec.name,
        config: defaultConfig,
        disabled: false,
        retry_count: 0,
        retry_backoff_seconds: 1,
        timeout_seconds: null,
      },
    };
    set((s) => ({
      ...pushHistory(s),
      nodes: [...s.nodes, newNode],
      selectedNodeId: id,
    }));
    return id;
  },

  updateNodeData: (nodeId, patch) =>
    set((s) => ({
      ...pushHistory(s),
      nodes: s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, ...patch } } : n)),
    })),

  deleteSelected: () =>
    set((s) => {
      const selectedNodeIds = new Set(s.nodes.filter((n) => n.selected).map((n) => n.id));
      if (s.selectedNodeId) selectedNodeIds.add(s.selectedNodeId);
      const selectedEdgeIds = new Set(s.edges.filter((e) => e.selected).map((e) => e.id));
      if (selectedNodeIds.size === 0 && selectedEdgeIds.size === 0) return s;

      return {
        ...pushHistory(s),
        nodes: s.nodes.filter((n) => !selectedNodeIds.has(n.id)),
        edges: s.edges.filter(
          (e) =>
            !selectedEdgeIds.has(e.id) &&
            !selectedNodeIds.has(e.source) &&
            !selectedNodeIds.has(e.target),
        ),
        selectedNodeId: null,
      };
    }),

  copySelected: () => {
    const { nodes, selectedNodeId } = get();
    const chosen = nodes.filter((n) => n.selected || n.id === selectedNodeId);
    if (chosen.length > 0) {
      set({ clipboard: structuredClone(chosen) });
    }
  },

  pasteClipboard: () =>
    set((s) => {
      if (s.clipboard.length === 0) return s;
      const cloned = s.clipboard.map((n) => ({
        ...structuredClone(n),
        id: `${n.data.nodeType.replace(/[^a-z0-9]/gi, '_')}_${Math.random().toString(36).slice(2, 7)}`,
        position: { x: n.position.x + 48, y: n.position.y + 48 },
        selected: true,
      }));
      return {
        ...pushHistory(s),
        nodes: [...s.nodes.map((n) => ({ ...n, selected: false })), ...cloned],
        selectedNodeId: cloned[0]?.id ?? null,
      };
    }),

  duplicateSelected: () => {
    get().copySelected();
    get().pasteClipboard();
  },

  undo: () =>
    set((s) => {
      if (s.historyPast.length === 0) return s;
      const previous = s.historyPast[s.historyPast.length - 1];
      const current: Snapshot = {
        nodes: structuredClone(s.nodes),
        edges: structuredClone(s.edges),
      };
      return {
        nodes: previous.nodes,
        edges: previous.edges,
        historyPast: s.historyPast.slice(0, -1),
        historyFuture: [current, ...s.historyFuture.slice(0, 39)],
        isDirty: true,
      };
    }),

  redo: () =>
    set((s) => {
      if (s.historyFuture.length === 0) return s;
      const next = s.historyFuture[0];
      const current: Snapshot = {
        nodes: structuredClone(s.nodes),
        edges: structuredClone(s.edges),
      };
      return {
        nodes: next.nodes,
        edges: next.edges,
        historyPast: [...s.historyPast, current],
        historyFuture: s.historyFuture.slice(1),
        isDirty: true,
      };
    }),

  autoLayout: () =>
    set((s) => ({
      ...pushHistory(s),
      nodes: autoLayoutGraph(s.nodes, s.edges) as Node<StudioNodeData>[],
    })),

  setSelectedNodeId: (selectedNodeId) => set({ selectedNodeId }),
  setValidationIssues: (validationIssues) => set({ validationIssues }),

  setExecutionSteps: (steps) => {
    const byNode: Record<string, ExecutionStep> = {};
    for (const st of steps) {
      byNode[st.node_id] = st;
    }
    set((s) => ({
      stepResults: byNode,
      nodes: s.nodes.map((n) => ({
        ...n,
        data: {
          ...n.data,
          executionStatus: byNode[n.id]?.status,
        },
      })),
      edges: s.edges.map((e) => ({
        ...e,
        animated: byNode[e.source]?.status === 'succeeded' && byNode[e.target] !== undefined,
      })),
    }));
  },

  clearExecutionOverlay: () =>
    set((s) => ({
      stepResults: {},
      nodes: s.nodes.map((n) => ({
        ...n,
        data: { ...n.data, executionStatus: undefined },
      })),
      edges: s.edges.map((e) => ({ ...e, animated: false })),
    })),

  markClean: () => set({ isDirty: false }),

  toDefinition: (): WorkflowDefinition => {
    const { nodes, edges } = get();
    const defNodes: WorkflowNodeDef[] = nodes.map((n) => ({
      id: n.id,
      type: n.data.nodeType,
      label: n.data.label,
      position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
      config: n.data.config || {},
      disabled: Boolean(n.data.disabled),
      retry_count: n.data.retry_count ?? 0,
      retry_backoff_seconds: n.data.retry_backoff_seconds ?? 1,
      timeout_seconds: n.data.timeout_seconds ?? null,
      group_id: n.data.group_id ?? null,
    }));
    const defEdges = edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      source_handle: e.sourceHandle || 'out',
      target_handle: e.targetHandle || 'in',
      label: typeof e.label === 'string' ? e.label : null,
    }));
    return { nodes: defNodes, edges: defEdges, groups: [] };
  },
}));
