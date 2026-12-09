import React, { useEffect, useState } from 'react';
import { KeyRound, Lock, Plus, Trash2 } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { api } from '../lib/api';
import { formatRelativeTime } from '../lib/format';
import type { Credential } from '../types/openflow';

const PROVIDER_TEMPLATES: Record<string, string[]> = {
  http_bearer: ['token'],
  http_api_key: ['api_key', 'header_name'],
  smtp: ['host', 'port', 'username', 'password'],
  discord: ['webhook_url'],
  slack: ['webhook_url'],
  telegram: ['bot_token'],
  github: ['token'],
  webhook: ['secret'],
  openai_compatible: ['api_key'],
};

export const CredentialsPage: React.FC = () => {
  const [items, setItems] = useState<Credential[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState('');
  const [provider, setProvider] = useState('http_bearer');
  const [description, setDescription] = useState('');
  const [fields, setFields] = useState<Record<string, string>>({ token: '' });
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setItems(await api.listCredentials());
    } catch {
      setItems([]);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const selectProvider = (p: string) => {
    setProvider(p);
    const next: Record<string, string> = {};
    for (const k of PROVIDER_TEMPLATES[p] ?? ['token']) {
      next[k] = k === 'port' ? '587' : k === 'header_name' ? 'X-API-Key' : '';
    }
    setFields(next);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const cleaned: Record<string, string> = {};
      for (const [k, v] of Object.entries(fields)) {
        if (v.trim()) cleaned[k] = v.trim();
      }
      if (Object.keys(cleaned).length === 0) {
        setError('Provide at least one non-empty secret value.');
        return;
      }
      await api.createCredential({ name, provider, description, secrets: cleaned });
      setName('');
      setDescription('');
      selectProvider('http_bearer');
      setShowForm(false);
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-6 py-7 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Credentials Vault</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
            Encrypted at rest with authenticated Fernet encryption. Plaintext secrets are never sent back to the browser after saving.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold"
          style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
        >
          <Plus size={14} />
          Add Credential
        </button>
      </header>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="rounded-xl border p-5 space-y-4"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <div className="text-sm font-semibold">New Encrypted Credential</div>
          {error && (
            <div className="text-xs" style={{ color: 'var(--error)' }}>
              {error}
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs mb-1" style={{ color: 'var(--text-secondary)' }}>
                Credential Name (referenced by nodes)
              </label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. smtp_default"
                className="w-full rounded-lg border px-3 py-2 text-xs outline-none"
                style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
              />
            </div>
            <div>
              <label className="block text-xs mb-1" style={{ color: 'var(--text-secondary)' }}>
                Provider Type
              </label>
              <select
                value={provider}
                onChange={(e) => selectProvider(e.target.value)}
                className="w-full rounded-lg border px-3 py-2 text-xs outline-none"
                style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
              >
                {Object.keys(PROVIDER_TEMPLATES).map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs mb-1" style={{ color: 'var(--text-secondary)' }}>
              Description (optional)
            </label>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Where this credential is used"
              className="w-full rounded-lg border px-3 py-2 text-xs outline-none"
              style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {Object.entries(fields).map(([key, val]) => (
              <div key={key}>
                <label className="block text-xs mb-1 font-mono" style={{ color: 'var(--text-secondary)' }}>
                  {key}
                </label>
                <input
                  type={key === 'host' || key === 'port' || key === 'header_name' ? 'text' : 'password'}
                  value={val}
                  onChange={(e) => setFields((prev) => ({ ...prev, [key]: e.target.value }))}
                  className="w-full rounded-lg border px-3 py-2 text-xs outline-none"
                  style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)', color: 'var(--text-primary)' }}
                />
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-lg border px-3.5 py-2 text-xs"
              style={{ borderColor: 'var(--border-subtle)' }}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg px-4 py-2 text-xs font-semibold"
              style={{ backgroundColor: 'var(--accent)', color: '#101114' }}
            >
              Encrypt & Store
            </button>
          </div>
        </form>
      )}

      {items.length === 0 ? (
        <EmptyState
          icon={<KeyRound size={20} />}
          title="Vault is empty"
          description="Store API tokens, SMTP credentials, or webhook secrets here. OpenFlow automatically redacts stored secret values from execution logs."
        />
      ) : (
        <div
          className="overflow-hidden rounded-xl border divide-y"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          {items.map((cred) => (
            <div key={cred.id} className="flex items-center justify-between px-5 py-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Lock size={14} style={{ color: 'var(--success)' }} />
                  <span className="text-sm font-semibold">{cred.name}</span>
                  <span
                    className="rounded px-2 py-0.5 text-[11px] font-mono"
                    style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--text-secondary)' }}
                  >
                    {cred.provider}
                  </span>
                </div>
                {cred.description && (
                  <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                    {cred.description}
                  </p>
                )}
                <div className="text-[11px] font-mono" style={{ color: 'var(--text-secondary)' }}>
                  Encrypted keys: {cred.field_keys.join(', ')} · Updated {formatRelativeTime(cred.updated_at)}
                </div>
              </div>
              <button
                type="button"
                title="Delete credential"
                onClick={async () => {
                  if (!window.confirm(`Delete credential "${cred.name}"?`)) return;
                  await api.deleteCredential(cred.id);
                  load();
                }}
                className="rounded-md p-2 hover:opacity-80"
                style={{ color: 'var(--error)' }}
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
