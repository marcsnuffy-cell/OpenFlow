import React from 'react';

interface EmptyStateProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ icon, title, description, action }) => (
  <div
    className="flex flex-col items-center justify-center rounded-xl border border-dashed px-8 py-14 text-center"
    style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
  >
    <div
      className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg"
      style={{ backgroundColor: 'var(--bg-surface)', color: 'var(--accent)' }}
    >
      {icon}
    </div>
    <h3 className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>
      {title}
    </h3>
    <p className="mt-1.5 max-w-md text-sm" style={{ color: 'var(--text-secondary)' }}>
      {description}
    </p>
    {action && <div className="mt-5">{action}</div>}
  </div>
);
