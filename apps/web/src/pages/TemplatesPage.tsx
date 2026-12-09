import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Download, FileCode2, Search } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { api } from '../lib/api';
import type { WorkflowTemplate } from '../types/openflow';

export const TemplatesPage: React.FC = () => {
  const navigate = useNavigate();
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [search, setSearch] = useState('');
  const [importingId, setImportingId] = useState<string | null>(null);

  useEffect(() => {
    api
      .listTemplates(search)
      .then((res) => setTemplates(res.items))
      .catch(() => setTemplates([]));
  }, [search]);

  const handleImport = async (tpl: WorkflowTemplate) => {
    setImportingId(tpl.id);
    try {
      const created = await api.importTemplate(tpl.id);
      navigate(`/studio/${created.id}`);
    } finally {
      setImportingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-7 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Verified Workflow Templates</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Ready-to-import workflows validated against your installed nodes. Every template executes locally.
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
            placeholder="Search templates..."
            className="w-full bg-transparent text-xs outline-none"
            style={{ color: 'var(--text-primary)' }}
          />
        </div>
      </header>

      {templates.length === 0 ? (
        <EmptyState
          icon={<FileCode2 size={20} />}
          title="No matching templates"
          description="Try clearing the search query or create a custom workflow in the Studio."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {templates.map((tpl) => (
            <div
              key={tpl.id}
              className="flex flex-col justify-between rounded-xl border p-5 space-y-4"
              style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
            >
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold">{tpl.name}</h2>
                    <div className="mt-0.5 text-xs" style={{ color: 'var(--accent)' }}>
                      {tpl.category} · {tpl.definition.nodes.length} nodes
                    </div>
                  </div>
                  <span className="text-[11px] font-mono" style={{ color: 'var(--text-secondary)' }}>
                    v{tpl.schema_version}
                  </span>
                </div>
                <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  {tpl.description}
                </p>
                <div
                  className="rounded-lg border p-3 text-xs space-y-1.5"
                  style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
                >
                  <div>
                    <span className="font-medium">Setup: </span>
                    <span style={{ color: 'var(--text-secondary)' }}>{tpl.setup_instructions}</span>
                  </div>
                  <div>
                    <span className="font-medium">Expected output: </span>
                    <span style={{ color: 'var(--text-secondary)' }}>{tpl.expected_output}</span>
                  </div>
                  <div>
                    <span className="font-medium">Credentials: </span>
                    <span style={{ color: 'var(--text-secondary)' }}>
                      {tpl.required_credentials.length > 0 ? tpl.required_credentials.join(', ') : 'None required'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between pt-1">
                <div className="flex flex-wrap gap-1">
                  {tpl.tags.map((t) => (
                    <span
                      key={t}
                      className="rounded px-2 py-0.5 text-[10px]"
                      style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--text-secondary)' }}
                    >
                      #{t}
                    </span>
                  ))}
                </div>
                <button
                  type="button"
                  disabled={importingId === tpl.id}
                  onClick={() => handleImport(tpl)}
                  className="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold disabled:opacity-50"
                  style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
                >
                  <Download size={13} />
                  {importingId === tpl.id ? 'Importing...' : 'Use Template'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
