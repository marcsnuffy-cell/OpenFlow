import React, { useEffect, useState } from 'react';
import { Plus, SlidersHorizontal, Trash2 } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { api } from '../lib/api';
import type { Variable } from '../types/openflow';

export const VariablesPage: React.FC = () => {
  const [items, setItems] = useState<Variable[]>([]);
  const [keyName, setKeyName] = useState('');
  const [value, setValue] = useState('');
  const [description, setDescription] = useState('');
  const [isSecret, setIsSecret] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setItems(await api.listVariables());
    } catch {
      setItems([]);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createVariable({
        key: keyName,
        value,
        scope: 'global',
        description,
        is_secret: isSecret,
      });
      setKeyName('');
      setValue('');
      setDescription('');
      setIsSecret(false);
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-6 py-7 space-y-6">
      <header>
        <h1 className="text-xl font-semibold tracking-tight">Variables</h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          Reusable configuration values accessible in any node expression via <code className="font-mono">{'{{ $vars.key }}'}</code>.
        </p>
      </header>

      <form
        onSubmit={handleAdd}
        className="rounded-xl border p-4 space-y-3"
        style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
      >
        {error && (
          <div className="text-xs" style={{ color: 'var(--error)' }}>
            {error}
          </div>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            required
            value={keyName}
            onChange={(e) => setKeyName(e.target.value)}
            placeholder="Key (e.g. default_email)"
            className="rounded-lg border px-3 py-2 font-mono text-xs outline-none"
            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
          />
          <input
            required
            type={isSecret ? 'password' : 'text'}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Value"
            className="rounded-lg border px-3 py-2 text-xs outline-none"
            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
          />
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Description (optional)"
            className="rounded-lg border px-3 py-2 text-xs outline-none"
            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
          />
        </div>
        <div className="flex items-center justify-between">
          <label className="inline-flex items-center gap-2 text-xs" style={{ color: 'var(--text-secondary)' }}>
            <input type="checkbox" checked={isSecret} onChange={(e) => setIsSecret(e.target.checked)} />
            Mask value in UI & redact from execution logs
          </label>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold"
            style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
          >
            <Plus size={14} />
            Add Variable
          </button>
        </div>
      </form>

      {items.length === 0 ? (
        <EmptyState
          icon={<SlidersHorizontal size={20} />}
          title="No variables defined"
          description="Create reusable global variables for folders, recipient emails, or API base URLs."
        />
      ) : (
        <div
          className="overflow-hidden rounded-xl border"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                <th className="px-4 py-3 font-medium">Key</th>
                <th className="px-4 py-3 font-medium">Value</th>
                <th className="px-4 py-3 font-medium">Scope</th>
                <th className="px-4 py-3 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
              {items.map((v) => (
                <tr key={v.id}>
                  <td className="px-4 py-3 font-mono font-medium">{v.key}</td>
                  <td className="px-4 py-3 font-mono" style={{ color: 'var(--text-secondary)' }}>
                    {v.value}
                  </td>
                  <td className="px-4 py-3 capitalize" style={{ color: 'var(--text-secondary)' }}>
                    {v.scope}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={async () => {
                        await api.deleteVariable(v.id);
                        load();
                      }}
                      className="rounded p-1 hover:opacity-80"
                      style={{ color: 'var(--error)' }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
