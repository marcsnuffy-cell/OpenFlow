import React, { useEffect, useState } from 'react';
import { Search, Shield } from 'lucide-react';
import { api } from '../lib/api';

export const IntegrationsPage: React.FC = () => {
  const [categories, setCategories] = useState<Array<{ category: string; count: number; nodes: any[] }>>([]);
  const [totalNodes, setTotalNodes] = useState(0);
  const [search, setSearch] = useState('');

  useEffect(() => {
    api
      .listIntegrations()
      .then((res) => {
        setCategories(res.categories);
        setTotalNodes(res.total_nodes);
      })
      .catch(() => {});
  }, []);

  const q = search.trim().toLowerCase();

  return (
    <div className="mx-auto max-w-6xl px-6 py-7 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Integrations & Node Catalogue</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            All {totalNodes} implemented nodes available right now in this local OpenFlow instance. Unimplemented integrations are not listed.
          </p>
        </div>
        <div
          className="flex w-72 items-center gap-2 rounded-lg border px-3 py-2"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <Search size={14} style={{ color: 'var(--text-secondary)' }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter nodes..."
            className="w-full bg-transparent text-xs outline-none"
            style={{ color: 'var(--text-primary)' }}
          />
        </div>
      </header>

      <div className="space-y-6">
        {categories.map((cat) => {
          const nodes = q
            ? cat.nodes.filter(
                (n) =>
                  n.name.toLowerCase().includes(q) ||
                  n.description.toLowerCase().includes(q) ||
                  n.type.toLowerCase().includes(q),
              )
            : cat.nodes;
          if (nodes.length === 0) return null;

          return (
            <section key={cat.category} className="space-y-3">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
                  {cat.category}
                </h2>
                <span className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
                  ({nodes.length})
                </span>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {nodes.map((node) => (
                  <div
                    key={node.type}
                    className="rounded-xl border p-4 space-y-2"
                    style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: node.color }}
                        />
                        <span className="truncate text-sm font-semibold">{node.name}</span>
                      </div>
                      {node.is_optional && (
                        <span
                          className="rounded px-1.5 py-0.5 text-[10px]"
                          style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--text-secondary)' }}
                        >
                          Optional
                        </span>
                      )}
                    </div>
                    <div className="font-mono text-[11px]" style={{ color: 'var(--accent)' }}>
                      {node.type}
                    </div>
                    <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                      {node.description}
                    </p>
                    {node.permissions?.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                        <Shield size={11} />
                        {node.permissions.join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
};
