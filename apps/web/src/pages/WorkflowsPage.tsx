import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Archive,
  Copy,
  Download,
  Pause,
  Play,
  Plus,
  Search,
  Star,
  Trash2,
  Upload,
  Workflow as WorkflowIcon,
} from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../lib/api';
import { formatRelativeTime } from '../lib/format';
import type { Workflow } from '../types/openflow';

export const WorkflowsPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [items, setItems] = useState<Workflow[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [archived, setArchived] = useState(false);
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [sortBy, setSortBy] = useState('updated_at');
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [feedback, setFeedback] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const pageSize = 12;

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listWorkflows({
        search,
        status: statusFilter,
        archived,
        favorites_only: favoritesOnly,
        sort_by: sortBy,
        sort_dir: sortBy === 'name' ? 'asc' : 'desc',
        page,
        page_size: pageSize,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err: any) {
      setFeedback(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, archived, favoritesOnly, sortBy, page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const runBulk = async (action: string) => {
    if (selectedIds.size === 0) return;
    if (action === 'delete' && !window.confirm(`Delete ${selectedIds.size} selected workflow(s)?`)) return;
    await api.bulkWorkflows(Array.from(selectedIds), action);
    setSelectedIds(new Set());
    setFeedback(`Applied "${action}" to selected workflows.`);
    load();
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      const created = await api.importWorkflow(parsed);
      setFeedback(`Imported "${created.name}".`);
      load();
    } catch (err: any) {
      setFeedback(`Import failed: ${err.message}`);
    } finally {
      e.target.value = '';
    }
  };

  const handleExport = async (wf: Workflow) => {
    const pkg = await api.exportWorkflow(wf.id);
    const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${wf.name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.openflow.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="mx-auto max-w-6xl px-6 py-7 space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Workflows</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Manage, schedule, duplicate, import, and organize your local automations ({total}).
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".json"
            className="hidden"
            onChange={handleImportFile}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium"
            style={{
              backgroundColor: 'var(--bg-secondary)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-primary)',
            }}
          >
            <Upload size={14} />
            Import JSON
          </button>
          <button
            type="button"
            onClick={() => navigate('/studio')}
            className="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold"
            style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
          >
            <Plus size={14} />
            New Workflow
          </button>
        </div>
      </header>

      {feedback && (
        <div
          className="flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <span>{feedback}</span>
          <button type="button" onClick={() => setFeedback(null)} style={{ color: 'var(--text-secondary)' }}>
            Dismiss
          </button>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2.5">
        <div
          className="flex flex-1 min-w-[220px] items-center gap-2 rounded-lg border px-3 py-2"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <Search size={14} style={{ color: 'var(--text-secondary)' }} />
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search workflows by name or description..."
            className="w-full bg-transparent text-xs outline-none"
            style={{ color: 'var(--text-primary)' }}
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border px-3 py-2 text-xs outline-none"
          style={{
            backgroundColor: 'var(--bg-secondary)',
            borderColor: 'var(--border-subtle)',
            color: 'var(--text-primary)',
          }}
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="draft">Draft</option>
          <option value="paused">Paused</option>
        </select>

        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="rounded-lg border px-3 py-2 text-xs outline-none"
          style={{
            backgroundColor: 'var(--bg-secondary)',
            borderColor: 'var(--border-subtle)',
            color: 'var(--text-primary)',
          }}
        >
          <option value="updated_at">Recently updated</option>
          <option value="created_at">Recently created</option>
          <option value="name">Name (A-Z)</option>
        </select>

        <button
          type="button"
          onClick={() => {
            setFavoritesOnly((v) => !v);
            setPage(1);
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium"
          style={{
            backgroundColor: favoritesOnly ? 'var(--accent-muted)' : 'var(--bg-secondary)',
            borderColor: favoritesOnly ? 'var(--accent)' : 'var(--border-subtle)',
            color: favoritesOnly ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <Star size={13} />
          Favorites
        </button>

        <button
          type="button"
          onClick={() => {
            setArchived((v) => !v);
            setPage(1);
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium"
          style={{
            backgroundColor: archived ? 'var(--accent-muted)' : 'var(--bg-secondary)',
            borderColor: archived ? 'var(--accent)' : 'var(--border-subtle)',
            color: archived ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <Archive size={13} />
          {archived ? 'Viewing Archived' : 'Archived'}
        </button>
      </div>

      {selectedIds.size > 0 && (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-4 py-2.5 text-xs"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--accent)' }}
        >
          <span className="font-medium">{selectedIds.size} selected</span>
          <div className="flex items-center gap-2">
            <button type="button" onClick={() => runBulk('activate')} className="rounded px-2.5 py-1 hover:underline">
              Activate
            </button>
            <button type="button" onClick={() => runBulk('pause')} className="rounded px-2.5 py-1 hover:underline">
              Pause
            </button>
            <button
              type="button"
              onClick={() => runBulk(archived ? 'unarchive' : 'archive')}
              className="rounded px-2.5 py-1 hover:underline"
            >
              {archived ? 'Restore' : 'Archive'}
            </button>
            <button
              type="button"
              onClick={() => runBulk('delete')}
              className="rounded px-2.5 py-1 hover:underline"
              style={{ color: 'var(--error)' }}
            >
              Delete
            </button>
          </div>
        </div>
      )}

      {!loading && items.length === 0 ? (
        <EmptyState
          icon={<WorkflowIcon size={20} />}
          title={archived ? 'No archived workflows' : 'No workflows found'}
          description="Create a workflow from scratch in the visual Studio, import a JSON export, or start from a verified template."
          action={
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => navigate('/templates')}
                className="rounded-lg border px-3.5 py-2 text-xs font-medium"
                style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
              >
                Explore Templates
              </button>
              <button
                type="button"
                onClick={() => navigate('/studio')}
                className="rounded-lg px-3.5 py-2 text-xs font-semibold"
                style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
              >
                Create Workflow
              </button>
            </div>
          }
        />
      ) : (
        <div
          className="overflow-hidden rounded-xl border"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <table className="w-full text-left text-xs">
            <thead>
              <tr
                className="border-b"
                style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}
              >
                <th className="w-9 px-3 py-3">
                  <input
                    type="checkbox"
                    aria-label="Select all workflows"
                    checked={items.length > 0 && selectedIds.size === items.length}
                    onChange={(e) =>
                      setSelectedIds(e.target.checked ? new Set(items.map((w) => w.id)) : new Set())
                    }
                  />
                </th>
                <th className="px-3 py-3 font-medium">Workflow</th>
                <th className="px-3 py-3 font-medium">Status</th>
                <th className="px-3 py-3 font-medium">Nodes</th>
                <th className="px-3 py-3 font-medium">Updated</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
              {items.map((wf) => (
                <tr key={wf.id} className="transition-colors hover:opacity-95">
                  <td className="px-3 py-3.5">
                    <input
                      type="checkbox"
                      aria-label={`Select ${wf.name}`}
                      checked={selectedIds.has(wf.id)}
                      onChange={() => toggleSelect(wf.id)}
                    />
                  </td>
                  <td className="px-3 py-3.5">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={async () => {
                          await api.updateWorkflow(wf.id, { is_favorite: !wf.is_favorite });
                          load();
                        }}
                        title="Toggle favorite"
                        style={{ color: wf.is_favorite ? 'var(--warning)' : 'var(--border-strong)' }}
                      >
                        <Star size={14} fill={wf.is_favorite ? 'currentColor' : 'none'} />
                      </button>
                      <button
                        type="button"
                        onClick={() => navigate(`/studio/${wf.id}`)}
                        className="text-left text-sm font-medium hover:underline"
                        style={{ color: 'var(--text-primary)' }}
                      >
                        {wf.name}
                      </button>
                    </div>
                    {wf.description && (
                      <div className="mt-0.5 pl-6 text-xs truncate max-w-md" style={{ color: 'var(--text-secondary)' }}>
                        {wf.description}
                      </div>
                    )}
                    {wf.tags.length > 0 && (
                      <div className="mt-1 pl-6 flex flex-wrap gap-1">
                        {wf.tags.map((t) => (
                          <span
                            key={t}
                            className="rounded px-1.5 py-0.5 text-[10px]"
                            style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--text-secondary)' }}
                          >
                            #{t}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-3.5">
                    <StatusBadge status={wf.status} />
                  </td>
                  <td className="px-3 py-3.5 font-mono" style={{ color: 'var(--text-secondary)' }}>
                    {wf.definition?.nodes?.length ?? 0}
                  </td>
                  <td className="px-3 py-3.5" style={{ color: 'var(--text-secondary)' }}>
                    {formatRelativeTime(wf.updated_at)}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        type="button"
                        title="Run now"
                        onClick={async () => {
                          try {
                            const ex = await api.executeWorkflow(wf.id);
                            setFeedback(`Executed "${wf.name}" -> ${ex.status}`);
                          } catch (err: any) {
                            setFeedback(`Execution error: ${err.message}`);
                          }
                        }}
                        className="rounded-md p-1.5 hover:opacity-80"
                        style={{ color: 'var(--success)' }}
                      >
                        <Play size={14} />
                      </button>
                      <button
                        type="button"
                        title={wf.is_active ? 'Pause schedule/webhook' : 'Activate'}
                        onClick={async () => {
                          await api.updateWorkflow(wf.id, { is_active: !wf.is_active });
                          load();
                        }}
                        className="rounded-md p-1.5 hover:opacity-80"
                        style={{ color: wf.is_active ? 'var(--warning)' : 'var(--text-secondary)' }}
                      >
                        <Pause size={14} />
                      </button>
                      <button
                        type="button"
                        title="Duplicate"
                        onClick={async () => {
                          await api.duplicateWorkflow(wf.id);
                          load();
                        }}
                        className="rounded-md p-1.5 hover:opacity-80"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        <Copy size={14} />
                      </button>
                      <button
                        type="button"
                        title="Export JSON"
                        onClick={() => handleExport(wf)}
                        className="rounded-md p-1.5 hover:opacity-80"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        <Download size={14} />
                      </button>
                      <button
                        type="button"
                        title="Delete"
                        onClick={async () => {
                          if (!window.confirm(`Delete workflow "${wf.name}"?`)) return;
                          await api.deleteWorkflow(wf.id);
                          load();
                        }}
                        className="rounded-md p-1.5 hover:opacity-80"
                        style={{ color: 'var(--error)' }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {totalPages > 1 && (
            <div
              className="flex items-center justify-between border-t px-4 py-2.5 text-xs"
              style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}
            >
              <span>
                Page {page} of {totalPages}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded border px-2.5 py-1 disabled:opacity-40"
                  style={{ borderColor: 'var(--border-subtle)' }}
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded border px-2.5 py-1 disabled:opacity-40"
                  style={{ borderColor: 'var(--border-subtle)' }}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
