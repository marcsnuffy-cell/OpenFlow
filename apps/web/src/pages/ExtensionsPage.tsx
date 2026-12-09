import React, { useEffect, useState } from 'react';
import { Puzzle, RefreshCw, ShieldAlert } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../lib/api';
import { useAppStore } from '../store/useAppStore';
import type { ExtensionItem } from '../types/openflow';

export const ExtensionsPage: React.FC = () => {
  const [items, setItems] = useState<ExtensionItem[]>([]);
  const [extDir, setExtDir] = useState('');
  const [enabled, setEnabled] = useState(true);
  const [reloading, setReloading] = useState(false);
  const loadNodeSpecs = useAppStore((s) => s.loadNodeSpecs);

  const load = async () => {
    try {
      const res = await api.listExtensions();
      setItems(res.items);
      setExtDir(res.extensions_dir);
      setEnabled(res.enabled);
    } catch {
      setItems([]);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleReload = async () => {
    setReloading(true);
    try {
      await api.reloadExtensions();
      await load();
      await loadNodeSpecs();
    } finally {
      setReloading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-6 py-7 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Local Extensions</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Author custom nodes locally using <code className="font-mono">packages/extension-sdk</code>. Directory:{' '}
            <code className="font-mono">{extDir || './extensions'}</code>
          </p>
        </div>
        <button
          type="button"
          disabled={reloading}
          onClick={handleReload}
          className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <RefreshCw size={14} className={reloading ? 'animate-spin' : ''} />
          Reload Extensions
        </button>
      </header>

      <div
        className="flex items-start gap-3 rounded-xl border p-4 text-xs"
        style={{
          backgroundColor: 'rgba(251, 191, 36, 0.08)',
          borderColor: 'var(--warning)',
          color: 'var(--text-primary)',
        }}
      >
        <ShieldAlert size={16} className="mt-0.5 shrink-0" style={{ color: 'var(--warning)' }} />
        <div>
          <strong>Trust Boundary Disclosure:</strong> Local Python extensions execute in-process and are{' '}
          <strong>not</strong> OS-sandboxed. OpenFlow does not auto-download or execute remote third-party code. Only
          place audited extensions in your local extensions folder, or set{' '}
          <code className="font-mono">OPENFLOW_ENABLE_EXTENSIONS=false</code>.
        </div>
      </div>

      {!enabled ? (
        <EmptyState
          icon={<Puzzle size={20} />}
          title="Extensions are disabled"
          description="Set OPENFLOW_ENABLE_EXTENSIONS=true in your environment to enable local extension loading."
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Puzzle size={20} />}
          title="No local extensions found"
          description="Create a folder with extension.json and node.py in ./extensions to register custom nodes."
        />
      ) : (
        <div className="space-y-3">
          {items.map((ext) => (
            <div
              key={ext.id}
              className="rounded-xl border p-5 space-y-2.5"
              style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="text-sm font-semibold">{ext.name}</span>
                  <span className="font-mono text-xs" style={{ color: 'var(--text-secondary)' }}>
                    v{ext.version}
                  </span>
                  <StatusBadge status={ext.status} />
                </div>
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  Author: {ext.author} · API {ext.compatible_api}
                </span>
              </div>
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                {ext.description}
              </p>
              {ext.error && (
                <div className="text-xs font-mono" style={{ color: 'var(--error)' }}>
                  Error: {ext.error}
                </div>
              )}
              <div className="flex flex-wrap gap-4 pt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                <span>
                  <strong>Nodes:</strong>{' '}
                  <span className="font-mono">{ext.node_types.join(', ') || 'None'}</span>
                </span>
                <span>
                  <strong>Declared Permissions:</strong>{' '}
                  <span className="font-mono">{ext.permissions.join(', ') || 'none'}</span>
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
