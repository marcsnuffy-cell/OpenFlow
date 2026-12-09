import React, { useEffect } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity,
  Bell,
  Blocks,
  BookOpen,
  CheckCheck,
  Command,
  FileCode2,
  GitBranch,
  KeyRound,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Puzzle,
  Settings,
  SlidersHorizontal,
  Trash2,
  Workflow,
  X,
} from 'lucide-react';
import { formatRelativeTime } from '../lib/format';
import { useAppStore } from '../store/useAppStore';
import { CommandPalette } from './CommandPalette';

const NAV_GROUPS = [
  {
    title: 'Workspace',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
      { to: '/workflows', label: 'Workflows', icon: Workflow },
      { to: '/studio', label: 'Studio', icon: GitBranch },
      { to: '/executions', label: 'Executions', icon: Activity },
    ],
  },
  {
    title: 'Build',
    items: [
      { to: '/integrations', label: 'Integrations', icon: Blocks },
      { to: '/templates', label: 'Templates', icon: FileCode2 },
      { to: '/credentials', label: 'Credentials', icon: KeyRound },
      { to: '/variables', label: 'Variables', icon: SlidersHorizontal },
      { to: '/extensions', label: 'Extensions', icon: Puzzle },
    ],
  },
  {
    title: 'System',
    items: [
      { to: '/settings', label: 'Settings', icon: Settings },
      { to: '/docs', label: 'Documentation', icon: BookOpen },
    ],
  },
];

export const AppShell: React.FC = () => {
  const {
    sidebarCollapsed,
    toggleSidebar,
    setCommandPaletteOpen,
    notificationsOpen,
    setNotificationsOpen,
    notifications,
    loadNodeSpecs,
    loadNotifications,
    markNotificationRead,
    markAllNotificationsRead,
    clearNotifications,
  } = useAppStore();
  const location = useLocation();

  useEffect(() => {
    loadNodeSpecs();
    loadNotifications();
  }, [loadNodeSpecs, loadNotifications]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const isStudio = location.pathname.startsWith('/studio');

  return (
    <div className="flex h-screen w-screen overflow-hidden" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <aside
        aria-label="Primary navigation"
        className="flex shrink-0 flex-col border-r transition-all duration-150"
        style={{
          width: sidebarCollapsed ? 64 : 232,
          backgroundColor: 'var(--bg-secondary)',
          borderColor: 'var(--border-subtle)',
        }}
      >
        <div
          className="flex h-14 items-center justify-between border-b px-3.5"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg font-bold text-sm"
              style={{ backgroundColor: 'var(--accent-muted)', color: 'var(--accent)' }}
            >
              OF
            </div>
            {!sidebarCollapsed && (
              <div className="truncate">
                <div className="text-sm font-semibold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                  OpenFlow
                </div>
                <div className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                  Local-first v0.1
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={toggleSidebar}
            title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="rounded-md p-1.5 transition-colors hover:opacity-80"
            style={{ color: 'var(--text-secondary)' }}
          >
            {sidebarCollapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        </div>

        <div className="px-2.5 pt-3">
          <button
            type="button"
            onClick={() => setCommandPaletteOpen(true)}
            className="flex w-full items-center justify-between rounded-lg border px-2.5 py-1.5 text-xs transition-colors"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-secondary)',
            }}
          >
            <span className="flex items-center gap-2">
              <Command size={13} />
              {!sidebarCollapsed && <span>Quick jump...</span>}
            </span>
            {!sidebarCollapsed && <kbd className="text-[11px]">Ctrl K</kbd>}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              {!sidebarCollapsed && (
                <div
                  className="mb-1.5 px-2 text-[11px] font-medium uppercase tracking-wider"
                  style={{ color: 'var(--text-secondary)' }}
                >
                  {group.title}
                </div>
              )}
              <div className="space-y-0.5">
                {group.items.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    title={sidebarCollapsed ? label : undefined}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors ${
                        isActive ? 'of-nav-active' : ''
                      }`
                    }
                    style={({ isActive }) => ({
                      backgroundColor: isActive ? 'var(--accent-muted)' : 'transparent',
                      color: isActive ? 'var(--accent)' : 'var(--text-secondary)',
                    })}
                  >
                    <Icon size={17} className="shrink-0" />
                    {!sidebarCollapsed && <span className="truncate">{label}</span>}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div
          className="flex items-center justify-between border-t px-3 py-2.5"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <button
            type="button"
            onClick={() => {
              loadNotifications();
              setNotificationsOpen(!notificationsOpen);
            }}
            className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs font-medium transition-colors"
            style={{ color: unreadCount > 0 ? 'var(--text-primary)' : 'var(--text-secondary)' }}
          >
            <Bell size={15} style={{ color: unreadCount > 0 ? 'var(--warning)' : 'var(--text-secondary)' }} />
            {!sidebarCollapsed && <span>Alerts</span>}
            {unreadCount > 0 && (
              <span
                className="rounded-full px-1.5 py-0.5 text-[10px] font-semibold"
                style={{ backgroundColor: 'rgba(248, 113, 113, 0.18)', color: 'var(--error)' }}
              >
                {unreadCount}
              </span>
            )}
          </button>
          {!sidebarCollapsed && (
            <span className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
              127.0.0.1
            </span>
          )}
        </div>
      </aside>

      <main className={`flex-1 ${isStudio ? 'overflow-hidden' : 'overflow-y-auto'}`}>
        <Outlet />
      </main>

      {notificationsOpen && (
        <div
          className="fixed right-4 bottom-4 z-40 flex max-h-[75vh] w-96 flex-col overflow-hidden rounded-xl border shadow-2xl"
          style={{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <div
            className="flex items-center justify-between border-b px-4 py-3"
            style={{ borderColor: 'var(--border-subtle)' }}
          >
            <span className="text-sm font-semibold">Notifications</span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={markAllNotificationsRead}
                title="Mark all read"
                className="rounded p-1 hover:opacity-80"
                style={{ color: 'var(--text-secondary)' }}
              >
                <CheckCheck size={15} />
              </button>
              <button
                type="button"
                onClick={clearNotifications}
                title="Clear all"
                className="rounded p-1 hover:opacity-80"
                style={{ color: 'var(--text-secondary)' }}
              >
                <Trash2 size={15} />
              </button>
              <button
                type="button"
                onClick={() => setNotificationsOpen(false)}
                aria-label="Close notifications"
                className="rounded p-1 hover:opacity-80"
                style={{ color: 'var(--text-secondary)' }}
              >
                <X size={15} />
              </button>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto divide-y" style={{ borderColor: 'var(--border-subtle)' }}>
            {notifications.length === 0 ? (
              <div className="p-6 text-center text-sm" style={{ color: 'var(--text-secondary)' }}>
                No execution alerts yet.
              </div>
            ) : (
              notifications.map((n) => (
                <div
                  key={n.id}
                  onClick={() => !n.is_read && markNotificationRead(n.id)}
                  className="cursor-pointer px-4 py-3 transition-colors"
                  style={{
                    backgroundColor: n.is_read ? 'transparent' : 'var(--bg-surface)',
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className="text-xs font-semibold"
                      style={{
                        color:
                          n.level === 'error'
                            ? 'var(--error)'
                            : n.level === 'warning'
                              ? 'var(--warning)'
                              : n.level === 'success'
                                ? 'var(--success)'
                                : 'var(--accent)',
                      }}
                    >
                      {n.title}
                    </span>
                    <span className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                      {formatRelativeTime(n.created_at)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                    {n.message}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      <CommandPalette />
    </div>
  );
};
