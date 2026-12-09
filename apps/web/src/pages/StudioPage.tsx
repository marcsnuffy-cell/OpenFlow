import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  SelectionMode,
  useReactFlow,
} from '@xyflow/react';
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  Download,
  LayoutGrid,
  Play,
  Redo2,
  Save,
  Search,
  Undo2,
  Upload,
} from 'lucide-react';
import { NodeInspector } from '../components/NodeInspector';
import { StatusBadge } from '../components/StatusBadge';
import { StudioNode } from '../components/StudioNode';
import { api } from '../lib/api';
import { useAppStore } from '../store/useAppStore';
import { useStudioStore } from '../store/useStudioStore';
import type { NodeSpec } from '../types/openflow';

const nodeTypes = { studioNode: StudioNode };

const StudioCanvasInner: React.FC = () => {
  const { workflowId: routeId } = useParams();
  const navigate = useNavigate();
  const { screenToFlowPosition, fitView } = useReactFlow();
  const importRef = useRef<HTMLInputElement>(null);

  const nodeSpecs = useAppStore((s) => s.nodeSpecs);
  const loadNotifications = useAppStore((s) => s.loadNotifications);

  const {
    workflowId,
    workflowName,
    workflowDescription,
    workflowTags,
    isActive,
    isDirty,
    nodes,
    edges,
    validationIssues,
    historyPast,
    historyFuture,
    loadWorkflowData,
    setMetadata,
    onNodesChange,
    onEdgesChange,
    onConnect,
    addNodeFromSpec,
    deleteSelected,
    duplicateSelected,
    copySelected,
    pasteClipboard,
    undo,
    redo,
    autoLayout,
    setSelectedNodeId,
    setValidationIssues,
    setExecutionSteps,
    markClean,
    toDefinition,
  } = useStudioStore();

  const [paletteSearch, setPaletteSearch] = useState('');
  const [snapToGrid, setSnapToGrid] = useState(true);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [statusBanner, setStatusBanner] = useState<{ kind: 'info' | 'success' | 'error'; text: string } | null>(null);
  const [inspectorWidth, setInspectorWidth] = useState(340);

  // Load workflow when route changes
  useEffect(() => {
    if (!routeId) {
      loadWorkflowData({
        id: null,
        name: 'Untitled Workflow',
        description: '',
        tags: [],
        isActive: false,
        definition: {
          nodes: [
            {
              id: 'trigger_start',
              type: 'trigger.manual',
              label: 'Manual Trigger',
              position: { x: 100, y: 160 },
              config: { default_payload: {} },
            },
          ],
          edges: [],
          groups: [],
        },
      });
      return;
    }

    api
      .getWorkflow(routeId)
      .then((wf) => {
        loadWorkflowData({
          id: wf.id,
          name: wf.name,
          description: wf.description,
          tags: wf.tags,
          isActive: wf.is_active,
          definition: wf.definition,
        });
        setTimeout(() => fitView({ padding: 0.2 }), 60);
      })
      .catch((err: any) => {
        setStatusBanner({ kind: 'error', text: `Failed to load workflow: ${err.message}` });
      });
  }, [routeId, loadWorkflowData, fitView]);

  // Inline live validation against backend validator
  useEffect(() => {
    const timer = setTimeout(() => {
      if (nodes.length === 0) {
        setValidationIssues([]);
        return;
      }
      api
        .validateWorkflow(toDefinition())
        .then((res) => setValidationIssues(res.issues))
        .catch(() => {});
    }, 350);
    return () => clearTimeout(timer);
  }, [nodes, edges, toDefinition, setValidationIssues]);

  const handleSave = useCallback(async (): Promise<string | null> => {
    setSaving(true);
    try {
      const def = toDefinition();
      if (workflowId) {
        const updated = await api.updateWorkflow(workflowId, {
          name: workflowName,
          description: workflowDescription,
          tags: workflowTags,
          is_active: isActive,
          definition: def,
        });
        markClean();
        setStatusBanner({ kind: 'success', text: `Saved "${updated.name}".` });
        return updated.id;
      }
      const created = await api.createWorkflow({
        name: workflowName,
        description: workflowDescription,
        tags: workflowTags,
        is_active: isActive,
        definition: def,
      });
      loadWorkflowData({
        id: created.id,
        name: created.name,
        description: created.description,
        tags: created.tags,
        isActive: created.is_active,
        definition: created.definition,
      });
      navigate(`/studio/${created.id}`, { replace: true });
      setStatusBanner({ kind: 'success', text: `Created "${created.name}".` });
      return created.id;
    } catch (err: any) {
      setStatusBanner({ kind: 'error', text: `Save failed: ${err.message}` });
      return null;
    } finally {
      setSaving(false);
    }
  }, [
    workflowId,
    workflowName,
    workflowDescription,
    workflowTags,
    isActive,
    toDefinition,
    markClean,
    loadWorkflowData,
    navigate,
  ]);

  const handleExecute = useCallback(async () => {
    const errIssues = validationIssues.filter((i) => i.level === 'error');
    if (errIssues.length > 0) {
      setStatusBanner({ kind: 'error', text: `Cannot run invalid workflow: ${errIssues[0].message}` });
      return;
    }
    setRunning(true);
    try {
      const id = isDirty || !workflowId ? await handleSave() : workflowId;
      if (!id) return;
      const exec = await api.executeWorkflow(id, {});
      setExecutionSteps(exec.steps ?? []);
      loadNotifications();
      setStatusBanner({
        kind: exec.status === 'succeeded' ? 'success' : 'error',
        text:
          exec.status === 'succeeded'
            ? `Execution succeeded in ${Math.round(exec.duration_ms ?? 0)} ms (${exec.steps?.length ?? 0} steps).`
            : `Execution ${exec.status}: ${exec.error_message ?? 'Check node output'}`,
      });
    } catch (err: any) {
      setStatusBanner({ kind: 'error', text: `Execution failed: ${err.message}` });
    } finally {
      setRunning(false);
    }
  }, [validationIssues, isDirty, workflowId, handleSave, setExecutionSteps, loadNotifications]);

  // Keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput = target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        handleSave();
        return;
      }
      if (inInput) return;

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && !e.shiftKey) {
        e.preventDefault();
        undo();
      } else if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z'))) {
        e.preventDefault();
        redo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c') {
        e.preventDefault();
        copySelected();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v') {
        e.preventDefault();
        pasteClipboard();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        duplicateSelected();
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault();
        deleteSelected();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleSave, undo, redo, copySelected, pasteClipboard, duplicateSelected, deleteSelected]);

  const groupedSpecs = useMemo(() => {
    const q = paletteSearch.trim().toLowerCase();
    const filtered = q
      ? nodeSpecs.filter(
          (s) =>
            s.name.toLowerCase().includes(q) ||
            s.type.toLowerCase().includes(q) ||
            s.category.toLowerCase().includes(q),
        )
      : nodeSpecs;
    const map = new Map<string, NodeSpec[]>();
    for (const s of filtered) {
      if (!map.has(s.category)) map.set(s.category, []);
      map.get(s.category)!.push(s);
    }
    return Array.from(map.entries());
  }, [nodeSpecs, paletteSearch]);

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();
      const rawType = event.dataTransfer.getData('application/openflow-node');
      const spec = nodeSpecs.find((s) => s.type === rawType);
      if (!spec) return;
      const pos = screenToFlowPosition({ x: event.clientX, y: event.clientY });
      addNodeFromSpec(spec, pos);
    },
    [nodeSpecs, screenToFlowPosition, addNodeFromSpec],
  );

  const exportJson = () => {
    const pkg = {
      schema_version: 1,
      exported_at: new Date().toISOString(),
      name: workflowName,
      description: workflowDescription,
      tags: workflowTags,
      definition: toDefinition(),
      settings: { timeout_seconds: 120, max_retries: 0, notify_on_failure: true, notify_on_success: false },
    };
    const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${workflowName.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.openflow.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const importJson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      loadWorkflowData({
        id: workflowId,
        name: parsed.name || workflowName,
        description: parsed.description || '',
        tags: parsed.tags || [],
        isActive: false,
        definition: parsed.definition || { nodes: [], edges: [], groups: [] },
      });
      setStatusBanner({ kind: 'success', text: 'Loaded workflow JSON into Studio. Click Save to persist.' });
    } catch (err: any) {
      setStatusBanner({ kind: 'error', text: `Invalid JSON: ${err.message}` });
    } finally {
      e.target.value = '';
    }
  };

  const errorCount = validationIssues.filter((i) => i.level === 'error').length;

  return (
    <div className="flex h-full flex-col">
      {/* Contextual Studio Toolbar */}
      <header
        className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-2.5"
        style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
      >
        <div className="flex items-center gap-3 min-w-0">
          <input
            aria-label="Workflow name"
            value={workflowName}
            onChange={(e) => setMetadata({ name: e.target.value })}
            className="w-56 rounded-lg border border-transparent bg-transparent px-2 py-1 text-sm font-semibold outline-none focus:border-[var(--border-strong)]"
            style={{ color: 'var(--text-primary)' }}
          />
          <StatusBadge status={isActive ? 'active' : 'draft'} />
          {isDirty && (
            <span className="text-[11px]" style={{ color: 'var(--warning)' }}>
              Unsaved
            </span>
          )}
          {errorCount > 0 ? (
            <span
              className="inline-flex items-center gap-1 text-xs"
              style={{ color: 'var(--error)' }}
              title={validationIssues.map((i) => i.message).join('\n')}
            >
              <AlertTriangle size={13} />
              {errorCount} issue{errorCount > 1 ? 's' : ''}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--success)' }}>
              <CheckCircle2 size={13} />
              Valid DAG
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <ToolbarIconButton title="Undo (Ctrl+Z)" disabled={historyPast.length === 0} onClick={undo}>
            <Undo2 size={14} />
          </ToolbarIconButton>
          <ToolbarIconButton title="Redo (Ctrl+Y)" disabled={historyFuture.length === 0} onClick={redo}>
            <Redo2 size={14} />
          </ToolbarIconButton>
          <ToolbarIconButton title="Duplicate selected (Ctrl+D)" onClick={duplicateSelected}>
            <Copy size={14} />
          </ToolbarIconButton>
          <ToolbarIconButton
            title="Auto-layout graph"
            onClick={() => {
              autoLayout();
              setTimeout(() => fitView({ padding: 0.2 }), 40);
            }}
          >
            <LayoutGrid size={14} />
          </ToolbarIconButton>

          <label className="mx-1.5 inline-flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
            <input type="checkbox" checked={snapToGrid} onChange={(e) => setSnapToGrid(e.target.checked)} />
            Snap
          </label>

          <label className="mx-1.5 inline-flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setMetadata({ isActive: e.target.checked })}
            />
            Active
          </label>

          <input ref={importRef} type="file" accept=".json" className="hidden" onChange={importJson} />
          <ToolbarIconButton title="Import JSON" onClick={() => importRef.current?.click()}>
            <Upload size={14} />
          </ToolbarIconButton>
          <ToolbarIconButton title="Export JSON" onClick={exportJson}>
            <Download size={14} />
          </ToolbarIconButton>

          <button
            type="button"
            disabled={saving}
            onClick={() => handleSave()}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium disabled:opacity-50"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-primary)',
            }}
          >
            <Save size={13} />
            {saving ? 'Saving...' : 'Save'}
          </button>

          <button
            type="button"
            disabled={running}
            onClick={handleExecute}
            className="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50"
            style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
          >
            <Play size={13} />
            {running ? 'Running...' : 'Run'}
          </button>
        </div>
      </header>

      {statusBanner && (
        <div
          className="flex items-center justify-between border-b px-4 py-2 text-xs"
          style={{
            borderColor: 'var(--border-subtle)',
            backgroundColor:
              statusBanner.kind === 'error'
                ? 'rgba(248, 113, 113, 0.12)'
                : statusBanner.kind === 'success'
                  ? 'rgba(74, 222, 128, 0.1)'
                  : 'var(--bg-surface)',
            color:
              statusBanner.kind === 'error'
                ? 'var(--error)'
                : statusBanner.kind === 'success'
                  ? 'var(--success)'
                  : 'var(--text-primary)',
          }}
        >
          <span>{statusBanner.text}</span>
          <button type="button" onClick={() => setStatusBanner(null)} className="underline">
            Dismiss
          </button>
        </div>
      )}

      <div className="flex flex-1 overflow-hidden">
        {/* Left Node Palette */}
        <aside
          className="flex w-64 shrink-0 flex-col border-r"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <div className="border-b p-3" style={{ borderColor: 'var(--border-subtle)' }}>
            <div
              className="flex items-center gap-2 rounded-lg border px-2.5 py-1.5"
              style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
            >
              <Search size={13} style={{ color: 'var(--text-secondary)' }} />
              <input
                value={paletteSearch}
                onChange={(e) => setPaletteSearch(e.target.value)}
                placeholder="Search nodes..."
                className="w-full bg-transparent text-xs outline-none"
                style={{ color: 'var(--text-primary)' }}
              />
            </div>
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-4">
            {groupedSpecs.map(([cat, specs]) => (
              <div key={cat}>
                <div
                  className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider"
                  style={{ color: 'var(--text-secondary)' }}
                >
                  {cat} ({specs.length})
                </div>
                <div className="space-y-1">
                  {specs.map((spec) => (
                    <button
                      key={spec.type}
                      type="button"
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData('application/openflow-node', spec.type);
                        e.dataTransfer.effectAllowed = 'move';
                      }}
                      onClick={() =>
                        addNodeFromSpec(spec, {
                          x: 160 + nodes.length * 40,
                          y: 140 + (nodes.length % 4) * 80,
                        })
                      }
                      className="flex w-full items-center gap-2 rounded-lg border px-2.5 py-2 text-left transition-colors hover:border-[var(--accent)]"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        borderColor: 'var(--border-subtle)',
                      }}
                    >
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: spec.color }}
                      />
                      <div className="min-w-0">
                        <div className="truncate text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
                          {spec.name}
                        </div>
                        <div className="truncate text-[10px]" style={{ color: 'var(--text-secondary)' }}>
                          {spec.type}
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </aside>

        {/* Center React Flow Canvas */}
        <div className="relative flex-1" onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            onPaneClick={() => setSelectedNodeId(null)}
            snapToGrid={snapToGrid}
            snapGrid={[16, 16]}
            selectionOnDrag
            selectionMode={SelectionMode.Partial}
            fitView
          >
            <Background variant={BackgroundVariant.Dots} gap={18} size={1} color="var(--border-subtle)" />
            <MiniMap zoomable pannable nodeColor="#A78BFA" />
            <Controls />
          </ReactFlow>

          {validationIssues.length > 0 && (
            <div
              className="absolute bottom-3 left-14 z-10 max-w-md rounded-xl border p-3 text-xs shadow-lg"
              style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
            >
              <div className="mb-1.5 font-semibold" style={{ color: 'var(--text-primary)' }}>
                Validation ({validationIssues.length})
              </div>
              <ul className="space-y-1 max-h-28 overflow-y-auto">
                {validationIssues.map((issue, idx) => (
                  <li
                    key={idx}
                    onClick={() => issue.node_id && setSelectedNodeId(issue.node_id)}
                    className={issue.node_id ? 'cursor-pointer hover:underline' : ''}
                    style={{ color: issue.level === 'error' ? 'var(--error)' : 'var(--warning)' }}
                  >
                    [{issue.code}] {issue.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Resizable Right Node Inspector */}
        <div
          role="separator"
          aria-orientation="vertical"
          onMouseDown={(e) => {
            const startX = e.clientX;
            const startWidth = inspectorWidth;
            const onMove = (ev: MouseEvent) => {
              setInspectorWidth(Math.min(Math.max(startWidth - (ev.clientX - startX), 260), 540));
            };
            const onUp = () => {
              window.removeEventListener('mousemove', onMove);
              window.removeEventListener('mouseup', onUp);
            };
            window.addEventListener('mousemove', onMove);
            window.addEventListener('mouseup', onUp);
          }}
          className="w-1 cursor-col-resize transition-colors hover:bg-[var(--accent)]"
          style={{ backgroundColor: 'var(--border-subtle)' }}
        />
        <aside
          className="shrink-0 overflow-hidden"
          style={{ width: inspectorWidth, backgroundColor: 'var(--bg-secondary)' }}
        >
          <NodeInspector />
        </aside>
      </div>
    </div>
  );
};

const ToolbarIconButton: React.FC<{
  title: string;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}> = ({ title, disabled, onClick, children }) => (
  <button
    type="button"
    title={title}
    aria-label={title}
    disabled={disabled}
    onClick={onClick}
    className="rounded-lg border p-1.5 transition-colors disabled:opacity-40"
    style={{
      backgroundColor: 'var(--bg-surface)',
      borderColor: 'var(--border-subtle)',
      color: 'var(--text-primary)',
    }}
  >
    {children}
  </button>
);

export const StudioPage: React.FC = () => (
  <ReactFlowProvider>
    <StudioCanvasInner />
  </ReactFlowProvider>
);
