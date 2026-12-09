import React from 'react';
import { BookOpen, Keyboard, Lock, Terminal } from 'lucide-react';

export const DocsPage: React.FC = () => (
  <div className="mx-auto max-w-4xl px-6 py-7 space-y-6">
    <header>
      <h1 className="text-xl font-semibold tracking-tight">Documentation & Quick Reference</h1>
      <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
        Built-in guide for expressions, shortcuts, webhooks, and security boundaries. Full guides live in <code className="font-mono">docs/</code>.
      </p>
    </header>

    <section
      className="rounded-xl border p-5 space-y-3"
      style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
    >
      <div className="flex items-center gap-2 text-sm font-semibold">
        <Terminal size={15} style={{ color: 'var(--accent)' }} />
        Safe Expression Syntax
      </div>
      <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
        Use double braces <code className="font-mono">{'{{ ... }}'}</code> inside any text or JSON field. Expressions
        are parsed via a restricted Python AST evaluator (arbitrary code execution and <code className="font-mono">eval()</code> are blocked).
      </p>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs font-mono">
        {[
          ['{{ $input.field }}', 'Output field from immediate upstream node'],
          ['{{ $nodes.http_1.status_code }}', 'Output field from any earlier node by ID'],
          ['{{ $vars.recipient }}', 'Global or workflow variable'],
          ['{{ $trigger.payload }}', 'Initial trigger payload'],
          ['{{ upper(trim($input.name)) }}', 'Allowlisted pure helper functions'],
          ['{{ default($input.msg, "ok") }}', 'Safe fallback when empty or null'],
        ].map(([expr, desc]) => (
          <div
            key={expr}
            className="rounded-lg border p-2.5"
            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
          >
            <div style={{ color: 'var(--accent)' }}>{expr}</div>
            <div className="mt-1 font-sans text-[11px]" style={{ color: 'var(--text-secondary)' }}>
              {desc}
            </div>
          </div>
        ))}
      </div>
    </section>

    <section
      className="rounded-xl border p-5 space-y-3"
      style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
    >
      <div className="flex items-center gap-2 text-sm font-semibold">
        <Keyboard size={15} style={{ color: 'var(--accent)' }} />
        Studio Keyboard Shortcuts
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 text-xs">
        {[
          ['Ctrl / Cmd + K', 'Command Palette'],
          ['Ctrl / Cmd + S', 'Save Workflow'],
          ['Ctrl / Cmd + Z', 'Undo'],
          ['Ctrl / Cmd + Y', 'Redo'],
          ['Ctrl / Cmd + C / V', 'Copy / Paste Nodes'],
          ['Ctrl / Cmd + D', 'Duplicate Selected'],
          ['Delete / Backspace', 'Remove Selected'],
        ].map(([key, action]) => (
          <div
            key={key}
            className="flex items-center justify-between rounded-lg border px-3 py-2"
            style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border-subtle)' }}
          >
            <span style={{ color: 'var(--text-secondary)' }}>{action}</span>
            <kbd className="font-mono text-[11px]" style={{ color: 'var(--text-primary)' }}>
              {key}
            </kbd>
          </div>
        ))}
      </div>
    </section>

    <section
      className="rounded-xl border p-5 space-y-2.5"
      style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
    >
      <div className="flex items-center gap-2 text-sm font-semibold">
        <Lock size={15} style={{ color: 'var(--success)' }} />
        Security Guarantees & Known Limitations
      </div>
      <ul className="list-disc pl-5 space-y-1.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
        <li>Local file nodes only access directories configured in <code className="font-mono">OPENFLOW_ALLOWED_FILE_DIRS</code> (defaults to <code className="font-mono">./data/sandbox</code>).</li>
        <li>HTTP nodes block private/loopback/metadata IPs by default to prevent SSRF.</li>
        <li>External side effects (HTTP POST, SMTP, webhooks) are best-effort; OpenFlow does not claim exactly-once external delivery.</li>
        <li>Interrupted runs after an unexpected crash are automatically flagged as <code className="font-mono">interrupted</code> on restart rather than silently re-executed.</li>
      </ul>
    </section>

    <section
      className="rounded-xl border p-5 space-y-2"
      style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
    >
      <div className="flex items-center gap-2 text-sm font-semibold">
        <BookOpen size={15} style={{ color: 'var(--accent)' }} />
        Full Markdown Guides
      </div>
      <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
        See <code className="font-mono">docs/installation.md</code>, <code className="font-mono">docs/first-workflow.md</code>,{' '}
        <code className="font-mono">docs/node-reference.md</code>, <code className="font-mono">docs/security.md</code>,{' '}
        <code className="font-mono">docs/extensions.md</code>, and <code className="font-mono">docs/operations.md</code> in the repository.
      </p>
    </section>
  </div>
);
