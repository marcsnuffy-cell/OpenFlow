import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Activity, RefreshCw, RotateCcw, Search, Square, Trash2 } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../lib/api';
import { formatDuration, formatRelativeTime, prettyJson } from '../lib/format';
import type { Execution } from '../types/openflow';

export const ExecutionsPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedId = searchParams.get('selected') || '';

  const [items, setItems] = useState<Execution[]>([]);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<Execution | null>(null);
  const [loading, setLoading] = useState(true);

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listExecutions({ status: statusFilter, search, page_size: 40 });
      setItems(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!selectedId) {
      setSelected(null);
      return;
    }
    api
      .getExecution(selectedId)
      .then(setSelected)
      .catch(() => setSelected(null));
  }, [selectedId]);

  return (
    <div className="mx-auto max-w-6xl px-6 py-7 space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Execution History</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Inspect step-by-step inputs, outputs, redacted logs, and retry failed or interrupted runs ({total}).
          </p>
        </div>
        <button
          type="button"
          onClick={loadList}
          className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </header>

      <div className="flex flex-wrap items-center gap-2.5">
        <div
          className="flex flex-1 min-w-[220px] items-center gap-2 rounded-lg border px-3 py-2"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <Search size={14} style={{ color: 'var(--text-secondary)' }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by workflow name or error..."
            className="w-full bg-transparent text-xs outline-none"
            style={{ color: 'var(--text-primary)' }}
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border px-3 py-2 text-xs outline-none"
          style={{
            backgroundColor: 'var(--bg-secondary)',
            borderColor: 'var(--border-subtle)',
            color: 'var(--text-primary)',
          }}
        >
          <option value="">All statuses</option>
          <option value="succeeded">Succeeded</option>
          <option value="failed">Failed</option>
          <option value="running">Running</option>
          <option value="interrupted">Interrupted</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {!loading && items.length === 0 ? (
        <EmptyState
          icon={<Activity size={20} />}
          title="No executions recorded"
          description="Run any workflow manually, on a schedule, or via webhook to see detailed execution traces here."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div
            className="lg:col-span-5 overflow-hidden rounded-xl border divide-y"
            style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
          >
            {items.map((ex) => {
              const active = ex.id === selectedId;
              return (
                <div
                  key={ex.id}
                  onClick={() => setSearchParams({ selected: ex.id })}
                  className="cursor-pointer px-4 py-3 transition-colors"
                  style={{
                    backgroundColor: active ? 'var(--bg-surface)' : 'transparent',
                    borderColor: 'var(--border-subtle)',
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-medium">{ex.workflow_name}</span>
                    <StatusBadge status={ex.status} />
                  </div>
                  <div className="mt-1 flex items-center justify-between text-xs" style={{ color: 'var(--text-secondary)' }}>
                    <span>
                      {ex.trigger_type} · {formatRelativeTime(ex.started_at)}
                    </span>
                    <span className="font-mono">{formatDuration(ex.duration_ms)}</span>
                  </div>
                </div>
              );
            })}
          </div>

          <div
            className="lg:col-span-7 rounded-xl border p-5"
            style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
          >
            {!selected ? (
              <div className="py-16 text-center text-sm" style={{ color: 'var(--text-secondary)' }}>
                Select an execution on the left to inspect each node step.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b pb-3.5" style={{ borderColor: 'var(--border-subtle)' }}>
                  <div>
                    <div className="flex items-center gap-2.5">
                      <h2 className="text-base font-semibold">{selected.workflow_name}</h2>
                      <StatusBadge status={selected.status} />
                    </div>
                    <div className="mt-1 font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                      ID: {selected.id} · {formatDuration(selected.duration_ms)} · Trigger: {selected.trigger_type}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {selected.status === 'running' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await api.cancelExecution(selected.id);
                          loadList();
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs"
                        style={{ borderColor: 'var(--warning)', color: 'var(--warning)' }}
                      >
                        <Square size={12} /> Cancel
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={async () => {
                        const retried = await api.retryExecution(selected.id);
                        loadList();
                        setSearchParams({ selected: retried.id });
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium"
                      style={{ borderColor: 'var(--border-subtle)' }}
                    >
                      <RotateCcw size={12} /> Retry
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.deleteExecution(selected.id);
                        setSearchParams({});
                        loadList();
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs"
                      style={{ borderColor: 'var(--border-subtle)', color: 'var(--error)' }}
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>

                {selected.error_message && (
                  <div
                    className="rounded-lg border p-3 text-xs font-mono"
                    style={{
                      backgroundColor: 'rgba(248, 113, 113, 0.1)',
                      borderColor: 'var(--error)',
                      color: 'var(--error)',
                    }}
                  >
                    {selected.error_message}
                  </div>
                )}

                <div className="space-y-3">
                  <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
                    Steps ({selected.steps?.length ?? 0})
                  </div>
                  {(selected.steps ?? []).map((step) => (
                    <details
                      key={step.id}
                      open={step.status === 'failed'}
                      className="rounded-lg border p-3"
                      style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                    >
                      <summary className="flex cursor-pointer items-center justify-between text-xs font-medium">
                        <span className="flex items-center gap-2">
                          <StatusBadge status={step.status} />
                          <span>{step.node_label || step.node_id}</span>
                          <span className="font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                            ({step.node_type})
                          </span>
                        </span>
                        <span className="font-mono" style={{ color: 'var(--text-secondary)' }}>
                          {formatDuration(step.duration_ms)}
                        </span>
                      </summary>
                      <div className="mt-3 space-y-2.5">
                        {step.error_message && (
                          <div className="text-xs font-mono" style={{ color: 'var(--error)' }}>
                            {step.error_message}
                          </div>
                        )}
                        <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                          <div>
                            <div className="mb-1 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                              Input
                            </div>
                            <pre
                              className="max-h-40 overflow-auto rounded border p-2 font-mono text-[11px]"
                              style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                            >
                              {prettyJson(step.input_data ?? {})}
                            </pre>
                          </div>
                          <div>
                            <div className="mb-1 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                              Output
                            </div>
                            <pre
                              className="max-h-40 overflow-auto rounded border p-2 font-mono text-[11px]"
                              style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                            >
                              {prettyJson(step.output_data ?? {})}
                            </pre>
                          </div>
                        </div>
                        {step.logs.length > 0 && (
                          <div
                            className="rounded border p-2 font-mono text-[11px]"
                            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                          >
                            {step.logs.map((l, idx) => (
                              <div key={idx}>{l}</div>
                            ))}
                          </div>
                        )}
                      </div>
                    </details>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
