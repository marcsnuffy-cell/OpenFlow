import React from 'react';

const STATUS_STYLES: Record<string, { bg: string; fg: string; dot: string; label?: string }> = {
  succeeded: { bg: 'rgba(74, 222, 128, 0.12)', fg: 'var(--success)', dot: 'var(--success)' },
  active: { bg: 'rgba(74, 222, 128, 0.12)', fg: 'var(--success)', dot: 'var(--success)' },
  loaded: { bg: 'rgba(74, 222, 128, 0.12)', fg: 'var(--success)', dot: 'var(--success)' },
  running: { bg: 'rgba(167, 139, 250, 0.16)', fg: 'var(--accent)', dot: 'var(--accent)' },
  queued: { bg: 'rgba(167, 139, 250, 0.12)', fg: 'var(--accent)', dot: 'var(--accent)' },
  retrying: { bg: 'rgba(251, 191, 36, 0.14)', fg: 'var(--warning)', dot: 'var(--warning)' },
  paused: { bg: 'rgba(251, 191, 36, 0.14)', fg: 'var(--warning)', dot: 'var(--warning)' },
  interrupted: { bg: 'rgba(251, 191, 36, 0.14)', fg: 'var(--warning)', dot: 'var(--warning)' },
  failed: { bg: 'rgba(248, 113, 113, 0.14)', fg: 'var(--error)', dot: 'var(--error)' },
  invalid: { bg: 'rgba(248, 113, 113, 0.14)', fg: 'var(--error)', dot: 'var(--error)' },
  cancelled: { bg: 'rgba(146, 152, 166, 0.16)', fg: 'var(--text-secondary)', dot: 'var(--text-secondary)' },
  draft: { bg: 'rgba(146, 152, 166, 0.16)', fg: 'var(--text-secondary)', dot: 'var(--text-secondary)' },
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const key = status.toLowerCase();
  const style = STATUS_STYLES[key] ?? {
    bg: 'rgba(146, 152, 166, 0.14)',
    fg: 'var(--text-secondary)',
    dot: 'var(--text-secondary)',
  };

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium capitalize"
      style={{ backgroundColor: style.bg, color: style.fg }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: style.dot }} />
      {style.label ?? status}
    </span>
  );
};
