import React, { useEffect, useState } from 'react';
import { Database, Download, Shield, Trash2 } from 'lucide-react';
import { api } from '../lib/api';
import { useAppStore, type ThemeMode } from '../store/useAppStore';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme, reducedMotion, setReducedMotion } = useAppStore();
  const [runtime, setRuntime] = useState<Record<string, any> | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((res) => setRuntime(res.runtime))
      .catch(() => {});
  }, []);

  const handleTheme = async (mode: ThemeMode) => {
    setTheme(mode);
    try {
      await api.updateSettings({ theme: mode });
    } catch {
      // Local storage already updated
    }
  };

  const handleReducedMotion = async (checked: boolean) => {
    setReducedMotion(checked);
    try {
      await api.updateSettings({ reduced_motion: checked });
    } catch {
      // Local storage already updated
    }
  };

  const handleExportJsonBackup = async () => {
    const snap = await api.exportBackup();
    const blob = new Blob([JSON.stringify(snap, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `openflow-workspace-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setMessage('Exported portable JSON backup (credentials and secrets excluded).');
  };

  const handleSqliteBackup = async () => {
    try {
      const res = await api.createSqliteBackup();
      setMessage(`Created SQLite backup snapshot at ${res.backup_file}`);
    } catch (err: any) {
      setMessage(`Backup failed: ${err.message}`);
    }
  };

  const handlePrune = async () => {
    const res = await api.pruneExecutions(200);
    setMessage(`Pruned ${res.deleted} older execution record(s) (kept most recent 200).`);
  };

  return (
    <div className="mx-auto max-w-4xl px-6 py-7 space-y-6">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          Appearance, accessibility, storage backup, and runtime security posture.
        </p>
      </header>

      {message && (
        <div
          className="rounded-lg border px-4 py-2.5 text-xs"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--accent)' }}
        >
          {message}
        </div>
      )}

      <section
        className="rounded-xl border p-5 space-y-4"
        style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
      >
        <h2 className="text-sm font-semibold">Appearance & Accessibility</h2>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-sm font-medium">Theme</div>
            <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              Choose dark, light, or follow your operating system preference.
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            {(['dark', 'light', 'system'] as ThemeMode[]).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => handleTheme(mode)}
                className="rounded-lg border px-3 py-1.5 text-xs font-medium capitalize"
                style={{
                  backgroundColor: theme === mode ? 'var(--accent-muted)' : 'var(--bg-surface)',
                  borderColor: theme === mode ? 'var(--accent)' : 'var(--border-subtle)',
                  color: theme === mode ? 'var(--accent)' : 'var(--text-primary)',
                }}
              >
                {mode}
              </button>
            ))}
          </div>
        </div>

        <label className="flex items-center justify-between border-t pt-4" style={{ borderColor: 'var(--border-subtle)' }}>
          <div>
            <div className="text-sm font-medium">Reduced Motion</div>
            <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              Disable UI and edge animations for motion sensitivity.
            </div>
          </div>
          <input
            type="checkbox"
            checked={reducedMotion}
            onChange={(e) => handleReducedMotion(e.target.checked)}
          />
        </label>
      </section>

      <section
        className="rounded-xl border p-5 space-y-4"
        style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
      >
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Database size={15} style={{ color: 'var(--accent)' }} />
          Backup & Storage Maintenance
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            type="button"
            onClick={handleExportJsonBackup}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
          >
            <Download size={14} /> Export Workspace JSON
          </button>
          <button
            type="button"
            onClick={handleSqliteBackup}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
          >
            <Database size={14} /> Create SQLite Snapshot
          </button>
          <button
            type="button"
            onClick={handlePrune}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)', color: 'var(--warning)' }}
          >
            <Trash2 size={14} /> Prune History (Keep 200)
          </button>
        </div>
      </section>

      {runtime && (
        <section
          className="rounded-xl border p-5 space-y-3"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <div className="flex items-center gap-2 text-sm font-semibold">
            <Shield size={15} style={{ color: 'var(--success)' }} />
            Active Security & Runtime Configuration (Read-Only from .env)
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
            {Object.entries(runtime).map(([k, v]) => (
              <div
                key={k}
                className="flex flex-col rounded-lg border px-3 py-2"
                style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
              >
                <span style={{ color: 'var(--text-secondary)' }}>{k}</span>
                <span className="mt-0.5 truncate font-mono" title={String(v)}>
                  {Array.isArray(v) ? v.join(', ') : String(v)}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};
