import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  Blocks,
  BookOpen,
  FileCode2,
  GitBranch,
  KeyRound,
  LayoutDashboard,
  Plus,
  Puzzle,
  Search,
  Settings,
  SlidersHorizontal,
  Workflow as WorkflowIcon,
} from 'lucide-react';
import { api } from '../lib/api';
import { useAppStore } from '../store/useAppStore';
import type { Workflow } from '../types/openflow';

interface CommandItem {
  id: string;
  label: string;
  section: string;
  icon: React.ReactNode;
  action: () => void;
}

export const CommandPalette: React.FC = () => {
  const open = useAppStore((s) => s.commandPaletteOpen);
  const setOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setOpen(!open);
      } else if (e.key === 'Escape' && open) {
        setOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, setOpen]);

  useEffect(() => {
    if (!open) return;
    setQuery('');
    setActiveIndex(0);
    api
      .listWorkflows({ page_size: 20 })
      .then((res) => setWorkflows(res.items))
      .catch(() => setWorkflows([]));
  }, [open]);

  const items = useMemo<CommandItem[]>(() => {
    const navItems: CommandItem[] = [
      { id: 'new-wf', label: 'New Workflow in Studio', section: 'Actions', icon: <Plus size={15} />, action: () => navigate('/studio') },
      { id: 'nav-overview', label: 'Overview', section: 'Navigation', icon: <LayoutDashboard size={15} />, action: () => navigate('/') },
      { id: 'nav-workflows', label: 'Workflows', section: 'Navigation', icon: <WorkflowIcon size={15} />, action: () => navigate('/workflows') },
      { id: 'nav-studio', label: 'Workflow Studio', section: 'Navigation', icon: <GitBranch size={15} />, action: () => navigate('/studio') },
      { id: 'nav-executions', label: 'Execution History', section: 'Navigation', icon: <Activity size={15} />, action: () => navigate('/executions') },
      { id: 'nav-integrations', label: 'Integrations Catalogue', section: 'Navigation', icon: <Blocks size={15} />, action: () => navigate('/integrations') },
      { id: 'nav-templates', label: 'Templates', section: 'Navigation', icon: <FileCode2 size={15} />, action: () => navigate('/templates') },
      { id: 'nav-credentials', label: 'Credentials Vault', section: 'Navigation', icon: <KeyRound size={15} />, action: () => navigate('/credentials') },
      { id: 'nav-variables', label: 'Variables', section: 'Navigation', icon: <SlidersHorizontal size={15} />, action: () => navigate('/variables') },
      { id: 'nav-extensions', label: 'Extensions', section: 'Navigation', icon: <Puzzle size={15} />, action: () => navigate('/extensions') },
      { id: 'nav-settings', label: 'Settings', section: 'Navigation', icon: <Settings size={15} />, action: () => navigate('/settings') },
      { id: 'nav-docs', label: 'Documentation', section: 'Navigation', icon: <BookOpen size={15} />, action: () => navigate('/docs') },
    ];

    const wfItems: CommandItem[] = workflows.map((wf) => ({
      id: `wf-${wf.id}`,
      label: `Open "${wf.name}"`,
      section: 'Workflows',
      icon: <WorkflowIcon size={15} />,
      action: () => navigate(`/studio/${wf.id}`),
    }));

    const all = [...navItems, ...wfItems];
    const q = query.trim().toLowerCase();
    return q ? all.filter((i) => i.label.toLowerCase().includes(q) || i.section.toLowerCase().includes(q)) : all;
  }, [navigate, query, workflows]);

  if (!open) return null;

  const runItem = (item: CommandItem) => {
    setOpen(false);
    item.action();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20"
      style={{ backgroundColor: 'rgba(0,0,0,0.6)' }}
      onClick={() => setOpen(false)}
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div
        className="w-full max-w-lg overflow-hidden rounded-xl border shadow-2xl"
        style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className="flex items-center gap-2.5 border-b px-4 py-3"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <Search size={16} style={{ color: 'var(--text-secondary)' }} />
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') {
                e.preventDefault();
                setActiveIndex((i) => Math.min(i + 1, Math.max(items.length - 1, 0)));
              } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                setActiveIndex((i) => Math.max(i - 1, 0));
              } else if (e.key === 'Enter' && items[activeIndex]) {
                e.preventDefault();
                runItem(items[activeIndex]);
              }
            }}
            placeholder="Jump to page, workflow, or action..."
            className="w-full bg-transparent text-sm outline-none"
            style={{ color: 'var(--text-primary)' }}
          />
          <kbd
            className="rounded border px-1.5 py-0.5 text-[11px]"
            style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}
          >
            Esc
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {items.length === 0 ? (
            <div className="px-3 py-8 text-center text-sm" style={{ color: 'var(--text-secondary)' }}>
              No matching commands or workflows.
            </div>
          ) : (
            items.map((item, idx) => (
              <button
                key={item.id}
                type="button"
                onClick={() => runItem(item)}
                onMouseEnter={() => setActiveIndex(idx)}
                className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors"
                style={{
                  backgroundColor: idx === activeIndex ? 'var(--bg-surface)' : 'transparent',
                  color: 'var(--text-primary)',
                }}
              >
                <span className="flex items-center gap-2.5">
                  <span style={{ color: idx === activeIndex ? 'var(--accent)' : 'var(--text-secondary)' }}>
                    {item.icon}
                  </span>
                  {item.label}
                </span>
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {item.section}
                </span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
