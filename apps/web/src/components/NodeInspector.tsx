import React, { useEffect, useState } from 'react';
import { Play, Trash2, X } from 'lucide-react';
import { api } from '../lib/api';
import { prettyJson } from '../lib/format';
import { useAppStore } from '../store/useAppStore';
import { useStudioStore } from '../store/useStudioStore';
import type { Credential } from '../types/openflow';
import { StatusBadge } from './StatusBadge';

export const NodeInspector: React.FC = () => {
  const selectedNodeId = useStudioStore((s) => s.selectedNodeId);
  const node = useStudioStore((s) => s.nodes.find((n) => n.id === s.selectedNodeId));
  const stepResult = useStudioStore((s) => (s.selectedNodeId ? s.stepResults[s.selectedNodeId] : undefined));
  const updateNodeData = useStudioStore((s) => s.updateNodeData);
  const setSelectedNodeId = useStudioStore((s) => s.setSelectedNodeId);
  const deleteSelected = useStudioStore((s) => s.deleteSelected);

  const spec = useAppStore((s) => s.nodeSpecs.find((sp) => sp.type === node?.data.nodeType));

  const [tab, setTab] = useState<'config' | 'io' | 'test'>('config');
  const [credentials, setCredentials] = useState<Credential[]>([]);
  const [testInput, setTestInput] = useState('{}');
  const [testResult, setTestResult] = useState<Record<string, any> | null>(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    api
      .listCredentials()
      .then(setCredentials)
      .catch(() => setCredentials([]));
  }, [selectedNodeId]);

  useEffect(() => {
    setTestResult(null);
  }, [selectedNodeId]);

  if (!node) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center">
        <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
          No node selected
        </p>
        <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
          Click any node on the canvas to configure parameters, test execution, or inspect inputs and outputs.
        </p>
      </div>
    );
  }

  const updateConfigField = (fieldName: string, value: any) => {
    updateNodeData(node.id, {
      config: { ...(node.data.config || {}), [fieldName]: value },
    });
  };

  const runNodeTest = async () => {
    setTesting(true);
    try {
      const parsedInput = testInput.trim() ? JSON.parse(testInput) : {};
      const res = await api.testNode(
        {
          id: node.id,
          type: node.data.nodeType,
          label: node.data.label,
          position: node.position,
          config: node.data.config || {},
          disabled: node.data.disabled,
          retry_count: node.data.retry_count,
          retry_backoff_seconds: node.data.retry_backoff_seconds,
          timeout_seconds: node.data.timeout_seconds,
        },
        parsedInput,
      );
      setTestResult(res);
    } catch (err: any) {
      setTestResult({ status: 'failed', error: err?.message || String(err) });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="flex h-full flex-col">
      <div
        className="flex items-center justify-between border-b px-4 py-3"
        style={{ borderColor: 'var(--border-subtle)' }}
      >
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            {node.data.label || spec?.name}
          </div>
          <div className="truncate font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
            {node.data.nodeType} · {node.id}
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={deleteSelected}
            title="Delete node"
            className="rounded p-1.5 hover:opacity-80"
            style={{ color: 'var(--error)' }}
          >
            <Trash2 size={15} />
          </button>
          <button
            type="button"
            onClick={() => setSelectedNodeId(null)}
            title="Close inspector"
            className="rounded p-1.5 hover:opacity-80"
            style={{ color: 'var(--text-secondary)' }}
          >
            <X size={15} />
          </button>
        </div>
      </div>

      <div className="flex border-b px-3" style={{ borderColor: 'var(--border-subtle)' }}>
        {(['config', 'io', 'test'] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className="border-b-2 px-3 py-2 text-xs font-medium capitalize transition-colors"
            style={{
              borderColor: tab === t ? 'var(--accent)' : 'transparent',
              color: tab === t ? 'var(--text-primary)' : 'var(--text-secondary)',
            }}
          >
            {t === 'io' ? 'Input / Output' : t}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {tab === 'config' && (
          <>
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--text-secondary)' }}>
                Node Label
              </label>
              <input
                value={node.data.label}
                onChange={(e) => updateNodeData(node.id, { label: e.target.value })}
                className="w-full rounded-lg border px-3 py-1.5 text-sm outline-none"
                style={{
                  backgroundColor: 'var(--bg-primary)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>

            {spec?.description && (
              <p
                className="rounded-lg border px-3 py-2 text-xs"
                style={{
                  backgroundColor: 'var(--bg-primary)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-secondary)',
                }}
              >
                {spec.description}
              </p>
            )}

            {(spec?.fields ?? []).map((field) => {
              const value = node.data.config?.[field.name] ?? field.default ?? '';
              return (
                <div key={field.name}>
                  <label className="block text-xs font-medium mb-1" style={{ color: 'var(--text-primary)' }}>
                    {field.label}
                    {field.required && <span style={{ color: 'var(--error)' }}> *</span>}
                  </label>
                  {field.type === 'boolean' ? (
                    <label className="inline-flex items-center gap-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
                      <input
                        type="checkbox"
                        checked={Boolean(value)}
                        onChange={(e) => updateConfigField(field.name, e.target.checked)}
                      />
                      Enabled
                    </label>
                  ) : field.type === 'select' ? (
                    <select
                      value={String(value)}
                      onChange={(e) => updateConfigField(field.name, e.target.value)}
                      className="w-full rounded-lg border px-3 py-1.5 text-sm outline-none"
                      style={{
                        backgroundColor: 'var(--bg-primary)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    >
                      {field.options.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : field.type === 'credential' ? (
                    <select
                      value={String(value)}
                      onChange={(e) => updateConfigField(field.name, e.target.value)}
                      className="w-full rounded-lg border px-3 py-1.5 text-sm outline-none"
                      style={{
                        backgroundColor: 'var(--bg-primary)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    >
                      <option value="">None</option>
                      {credentials.map((c) => (
                        <option key={c.id} value={c.name}>
                          {c.name} ({c.provider})
                        </option>
                      ))}
                    </select>
                  ) : field.type === 'text' ? (
                    <textarea
                      rows={3}
                      value={String(value)}
                      placeholder={field.placeholder}
                      onChange={(e) => updateConfigField(field.name, e.target.value)}
                      className="w-full rounded-lg border px-3 py-1.5 font-mono text-xs outline-none"
                      style={{
                        backgroundColor: 'var(--bg-primary)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    />
                  ) : field.type === 'json' ? (
                    <JsonFieldEditor
                      value={value}
                      onChange={(parsed) => updateConfigField(field.name, parsed)}
                    />
                  ) : field.type === 'number' ? (
                    <input
                      type="number"
                      value={value}
                      onChange={(e) => updateConfigField(field.name, e.target.value === '' ? '' : Number(e.target.value))}
                      className="w-full rounded-lg border px-3 py-1.5 text-sm outline-none"
                      style={{
                        backgroundColor: 'var(--bg-primary)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    />
                  ) : (
                    <input
                      type={field.type === 'password' ? 'password' : 'text'}
                      value={String(value)}
                      placeholder={field.placeholder}
                      onChange={(e) => updateConfigField(field.name, e.target.value)}
                      className="w-full rounded-lg border px-3 py-1.5 font-mono text-xs outline-none"
                      style={{
                        backgroundColor: 'var(--bg-primary)',
                        borderColor: 'var(--border-subtle)',
                        color: 'var(--text-primary)',
                      }}
                    />
                  )}
                  {field.description && (
                    <p className="mt-1 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                      {field.description}
                    </p>
                  )}
                </div>
              );
            })}

            <div className="border-t pt-3 space-y-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
                Execution Policy
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] mb-1" style={{ color: 'var(--text-secondary)' }}>
                    Retries
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    value={node.data.retry_count ?? 0}
                    onChange={(e) => updateNodeData(node.id, { retry_count: Number(e.target.value) })}
                    className="w-full rounded-lg border px-2.5 py-1 text-xs"
                    style={{
                      backgroundColor: 'var(--bg-primary)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-primary)',
                    }}
                  />
                </div>
                <div>
                  <label className="block text-[11px] mb-1" style={{ color: 'var(--text-secondary)' }}>
                    Timeout (s)
                  </label>
                  <input
                    type="number"
                    min={1}
                    placeholder="Default"
                    value={node.data.timeout_seconds ?? ''}
                    onChange={(e) =>
                      updateNodeData(node.id, {
                        timeout_seconds: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                    className="w-full rounded-lg border px-2.5 py-1 text-xs"
                    style={{
                      backgroundColor: 'var(--bg-primary)',
                      borderColor: 'var(--border-subtle)',
                      color: 'var(--text-primary)',
                    }}
                  />
                </div>
              </div>
              <label className="inline-flex items-center gap-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
                <input
                  type="checkbox"
                  checked={Boolean(node.data.disabled)}
                  onChange={(e) => updateNodeData(node.id, { disabled: e.target.checked })}
                />
                Disable node (passthrough)
              </label>
            </div>
          </>
        )}

        {tab === 'io' && (
          <div className="space-y-3">
            {!stepResult ? (
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                Run this workflow to inspect this node&apos;s captured input, output, and logs.
              </p>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <StatusBadge status={stepResult.status} />
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                    {stepResult.duration_ms != null ? `${stepResult.duration_ms.toFixed(1)} ms` : ''}
                  </span>
                </div>
                {stepResult.error_message && (
                  <div
                    className="rounded-lg border p-2.5 text-xs"
                    style={{
                      borderColor: 'var(--error)',
                      backgroundColor: 'rgba(248,113,113,0.1)',
                      color: 'var(--error)',
                    }}
                  >
                    {stepResult.error_message}
                  </div>
                )}
                <div>
                  <div className="mb-1 text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Input
                  </div>
                  <pre
                    className="max-h-40 overflow-auto rounded-lg border p-2.5 font-mono text-[11px]"
                    style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                  >
                    {prettyJson(stepResult.input_data ?? {})}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Output
                  </div>
                  <pre
                    className="max-h-56 overflow-auto rounded-lg border p-2.5 font-mono text-[11px]"
                    style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                  >
                    {prettyJson(stepResult.output_data ?? {})}
                  </pre>
                </div>
                {stepResult.logs.length > 0 && (
                  <div>
                    <div className="mb-1 text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                      Logs
                    </div>
                    <div
                      className="rounded-lg border p-2.5 font-mono text-[11px] space-y-1"
                      style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                    >
                      {stepResult.logs.map((l, idx) => (
                        <div key={idx}>{l}</div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {tab === 'test' && (
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium mb-1" style={{ color: 'var(--text-secondary)' }}>
                Mock Input JSON ($input)
              </label>
              <textarea
                rows={4}
                value={testInput}
                onChange={(e) => setTestInput(e.target.value)}
                className="w-full rounded-lg border p-2.5 font-mono text-xs outline-none"
                style={{
                  backgroundColor: 'var(--bg-primary)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>
            <button
              type="button"
              disabled={testing}
              onClick={runNodeTest}
              className="inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-opacity disabled:opacity-50"
              style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
            >
              <Play size={13} />
              {testing ? 'Testing...' : 'Test This Node'}
            </button>
            {testResult && (
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <StatusBadge status={String(testResult.status)} />
                  {testResult.duration_ms != null && (
                    <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                      {testResult.duration_ms} ms
                    </span>
                  )}
                </div>
                <pre
                  className="max-h-64 overflow-auto rounded-lg border p-2.5 font-mono text-[11px]"
                  style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                >
                  {prettyJson(testResult)}
                </pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const JsonFieldEditor: React.FC<{ value: any; onChange: (val: any) => void }> = ({ value, onChange }) => {
  const [text, setText] = useState(() => (typeof value === 'string' ? value : prettyJson(value ?? {})));
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    setText(typeof value === 'string' ? value : prettyJson(value ?? {}));
  }, [value]);

  return (
    <div>
      <textarea
        rows={4}
        value={text}
        onChange={(e) => {
          const next = e.target.value;
          setText(next);
          if (!next.trim()) {
            setErr(null);
            onChange(null);
            return;
          }
          try {
            const parsed = JSON.parse(next);
            setErr(null);
            onChange(parsed);
          } catch (parseErr: any) {
            setErr(parseErr.message);
          }
        }}
        className="w-full rounded-lg border px-3 py-1.5 font-mono text-xs outline-none"
        style={{
          backgroundColor: 'var(--bg-primary)',
          borderColor: err ? 'var(--error)' : 'var(--border-subtle)',
          color: 'var(--text-primary)',
        }}
      />
      {err && (
        <p className="mt-1 text-[11px]" style={{ color: 'var(--error)' }}>
          Invalid JSON: {err}
        </p>
      )}
    </div>
  );
};
