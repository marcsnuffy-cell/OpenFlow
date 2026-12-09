import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Clock,
  Cpu,
  FileCode2,
  GitBranch,
  Plus,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../lib/api';
import { formatDuration, formatRelativeTime } from '../lib/format';
import type { SystemOverview } from '../types/openflow';

export const OverviewPage: React.FC = () => {
  const [data, setData] = useState<SystemOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getOverview());
    } catch (err: any) {
      setError(err?.message || 'Unable to connect to OpenFlow backend API.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const successRate =
    data && data.executions.total > 0
      ? Math.round((data.executions.succeeded / data.executions.total) * 100)
      : null;

  return (
    <div className="mx-auto max-w-6xl px-6 py-7 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Overview</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Local automation health, scheduled triggers, and recent execution activity.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors"
            style={{
              backgroundColor: 'var(--bg-secondary)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-primary)',
            }}
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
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

      {error && (
        <div
          className="rounded-xl border px-4 py-3 text-sm"
          style={{
            backgroundColor: 'rgba(248, 113, 113, 0.1)',
            borderColor: 'var(--error)',
            color: 'var(--error)',
          }}
        >
          {error} Ensure the OpenFlow backend is running at <code className="font-mono">http://127.0.0.1:8000</code>.
        </div>
      )}

      {data && (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile
              label="Active Workflows"
              value={`${data.workflows.active} / ${data.workflows.total}`}
              detail={`${data.scheduled_jobs.length} scheduled triggers`}
            />
            <MetricTile
              label="Success Rate"
              value={successRate === null ? '—' : `${successRate}%`}
              detail={`${data.executions.succeeded} succeeded · ${data.executions.failed} failed`}
              accent={data.executions.failed > 0 ? 'var(--warning)' : 'var(--success)'}
            />
            <MetricTile
              label="Available Nodes"
              value={String(data.nodes_count)}
              detail={`${data.credentials_count} credentials · ${data.variables_count} variables`}
            />
            <MetricTile
              label="Backend Footprint"
              value={`${data.runtime.rss_memory_mb.toFixed(1)} MB`}
              detail={`SQLite ${data.runtime.sqlite_journal_mode.toUpperCase()} · ${data.runtime.localhost_only ? 'Localhost' : 'Remote'}`}
              accent={data.runtime.rss_memory_mb < 300 ? 'var(--success)' : 'var(--warning)'}
            />
          </section>

          <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div
              className="lg:col-span-2 rounded-xl border"
              style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
            >
              <div
                className="flex items-center justify-between border-b px-5 py-3.5"
                style={{ borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Activity size={16} style={{ color: 'var(--accent)' }} />
                  Recent Executions
                </div>
                <Link
                  to="/executions"
                  className="inline-flex items-center gap-1 text-xs font-medium"
                  style={{ color: 'var(--accent)' }}
                >
                  View all <ArrowRight size={13} />
                </Link>
              </div>
              {data.recent_executions.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<GitBranch size={20} />}
                    title="No executions yet"
                    description="Create a workflow in the Studio or import a verified template to run your first local automation."
                    action={
                      <Link
                        to="/templates"
                        className="inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold"
                        style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
                      >
                        <FileCode2 size={14} />
                        Browse Templates
                      </Link>
                    }
                  />
                </div>
              ) : (
                <div className="divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
                  {data.recent_executions.map((ex) => (
                    <div
                      key={ex.id}
                      onClick={() => navigate(`/executions?selected=${ex.id}`)}
                      className="flex cursor-pointer items-center justify-between px-5 py-3 transition-colors hover:opacity-90"
                    >
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium">{ex.workflow_name}</div>
                        <div className="mt-0.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
                          {ex.trigger_type} · {formatRelativeTime(ex.started_at)}
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
                          {formatDuration(ex.duration_ms)}
                        </span>
                        <StatusBadge status={ex.status} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-4">
              <div
                className="rounded-xl border p-4"
                style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Clock size={15} style={{ color: 'var(--accent)' }} />
                  Scheduled Jobs
                </div>
                {data.scheduled_jobs.length === 0 ? (
                  <p className="mt-2.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
                    No active cron or interval workflows scheduled. Activate a workflow with a Cron or Interval trigger to schedule it.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-2.5">
                    {data.scheduled_jobs.map((job) => (
                      <li
                        key={job.id}
                        className="rounded-lg border px-3 py-2 text-xs"
                        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                      >
                        <div className="font-medium">{job.name}</div>
                        <div className="mt-0.5 font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                          Next: {job.next_run_time ? new Date(job.next_run_time).toLocaleString() : '—'}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div
                className="rounded-xl border p-4 space-y-2.5"
                style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <ShieldCheck size={15} style={{ color: 'var(--success)' }} />
                  Local-First Posture
                </div>
                <div className="space-y-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
                  <div className="flex justify-between">
                    <span>Binding</span>
                    <span className="font-mono" style={{ color: 'var(--text-primary)' }}>
                      {data.runtime.localhost_only ? '127.0.0.1 only' : 'Remote (auth)'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Vault Key Source</span>
                    <span className="font-mono" style={{ color: 'var(--text-primary)' }}>
                      {data.runtime.vault_key_source}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>SQLite Mode</span>
                    <span className="font-mono uppercase" style={{ color: 'var(--text-primary)' }}>
                      {data.runtime.sqlite_journal_mode}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="inline-flex items-center gap-1">
                      <Cpu size={12} /> Telemetry
                    </span>
                    <span className="font-mono" style={{ color: 'var(--success)' }}>
                      Disabled
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
};

const MetricTile: React.FC<{ label: string; value: string; detail: string; accent?: string }> = ({
  label,
  value,
  detail,
  accent,
}) => (
  <div
    className="rounded-xl border px-4 py-4"
    style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
  >
    <div className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
      {label}
    </div>
    <div className="mt-1.5 text-2xl font-semibold tracking-tight" style={{ color: accent ?? 'var(--text-primary)' }}>
      {value}
    </div>
    <div className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
      {detail}
    </div>
  </div>
);
