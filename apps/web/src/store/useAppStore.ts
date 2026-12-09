import { create } from 'zustand';
import { api } from '../lib/api';
import type { NodeSpec, NotificationItem } from '../types/openflow';

export type ThemeMode = 'dark' | 'light' | 'system';

interface AppState {
  theme: ThemeMode;
  reducedMotion: boolean;
  sidebarCollapsed: boolean;
  commandPaletteOpen: boolean;
  notificationsOpen: boolean;
  nodeSpecs: NodeSpec[];
  notifications: NotificationItem[];
  setTheme: (theme: ThemeMode) => void;
  setReducedMotion: (val: boolean) => void;
  toggleSidebar: () => void;
  setCommandPaletteOpen: (open: boolean) => void;
  setNotificationsOpen: (open: boolean) => void;
  loadNodeSpecs: () => Promise<void>;
  loadNotifications: () => Promise<void>;
  markNotificationRead: (id: string) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
  clearNotifications: () => Promise<void>;
}

function applyTheme(mode: ThemeMode) {
  const prefersDark =
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: dark)').matches;
  const resolved = mode === 'system' ? (prefersDark ? 'dark' : 'light') : mode;
  document.documentElement.setAttribute('data-theme', resolved);
}

const initialTheme = (localStorage.getItem('openflow_theme') as ThemeMode) || 'dark';
const initialReducedMotion = localStorage.getItem('openflow_reduced_motion') === 'true';
if (typeof document !== 'undefined') {
  applyTheme(initialTheme);
  document.documentElement.classList.toggle('reduced-motion', initialReducedMotion);
}

export const useAppStore = create<AppState>((set) => ({
  theme: initialTheme,
  reducedMotion: initialReducedMotion,
  sidebarCollapsed: false,
  commandPaletteOpen: false,
  notificationsOpen: false,
  nodeSpecs: [],
  notifications: [],

  setTheme: (theme) => {
    localStorage.setItem('openflow_theme', theme);
    applyTheme(theme);
    set({ theme });
  },

  setReducedMotion: (reducedMotion) => {
    localStorage.setItem('openflow_reduced_motion', String(reducedMotion));
    document.documentElement.classList.toggle('reduced-motion', reducedMotion);
    set({ reducedMotion });
  },

  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setCommandPaletteOpen: (commandPaletteOpen) => set({ commandPaletteOpen }),
  setNotificationsOpen: (notificationsOpen) => set({ notificationsOpen }),

  loadNodeSpecs: async () => {
    try {
      const res = await api.listNodes();
      set({ nodeSpecs: Array.isArray(res?.items) ? res.items : [] });
    } catch {
      // Handled gracefully when backend is unreachable
    }
  },

  loadNotifications: async () => {
    try {
      const items = await api.listNotifications();
      set({ notifications: Array.isArray(items) ? items : [] });
    } catch {
      // Ignore transient errors
    }
  },

  markNotificationRead: async (id) => {
    await api.markNotificationRead(id);
    set((s) => ({
      notifications: s.notifications.map((n) => (n.id === id ? { ...n, is_read: true } : n)),
    }));
  },

  markAllNotificationsRead: async () => {
    await api.markAllNotificationsRead();
    set((s) => ({
      notifications: s.notifications.map((n) => ({ ...n, is_read: true })),
    }));
  },

  clearNotifications: async () => {
    await api.clearNotifications();
    set({ notifications: [] });
  },
}));
