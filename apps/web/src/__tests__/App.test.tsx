import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from '../App';

describe('OpenFlow App Shell', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url.includes('/api/notifications')) {
          return { ok: true, status: 200, json: async () => [] };
        }
        if (url.includes('/api/nodes')) {
          return { ok: true, status: 200, json: async () => ({ total: 0, items: [] }) };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            version: '0.1.0',
            workflows: { total: 2, active: 1, archived: 0 },
            executions: { total: 3, succeeded: 3, failed: 0, running: 0, interrupted: 0, cancelled: 0 },
            credentials_count: 1,
            variables_count: 2,
            nodes_count: 30,
            unread_notifications: 0,
            scheduled_jobs: [],
            recent_executions: [],
            runtime: {
              rss_memory_mb: 64.5,
              sqlite_journal_mode: 'wal',
              vault_key_source: 'keyfile',
              localhost_only: true,
            },
          }),
        };
      }),
    );
  });

  it('renders primary navigation and overview heading', async () => {
    render(<App />);
    expect(screen.getByText('OpenFlow')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Workflows' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Studio' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Credentials' })).toBeInTheDocument();
    expect(await screen.findByText('64.5 MB')).toBeInTheDocument();
  });
});
