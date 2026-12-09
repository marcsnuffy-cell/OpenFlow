import React from 'react';
import { Handle, Position, type NodeProps, type Node } from '@xyflow/react';
import { AlertCircle, CheckCircle2, Clock, PauseCircle, XCircle } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { useStudioStore, type StudioNodeData } from '../store/useStudioStore';

export const StudioNode: React.FC<NodeProps<Node<StudioNodeData>>> = ({ id, data, selected }) => {
  const spec = useAppStore((s) => s.nodeSpecs.find((sp) => sp.type === data.nodeType));
  const issues = useStudioStore((s) => s.validationIssues.filter((i) => i.node_id === id));
  const hasValidationError = issues.some((i) => i.level === 'error');

  const accentColor = spec?.color ?? '#A78BFA';
  const inputs = spec?.inputs ?? [{ id: 'in', label: 'In' }];
  const outputs = spec?.outputs ?? [{ id: 'out', label: 'Out' }];

  const borderColor = selected
    ? 'var(--accent)'
    : hasValidationError || data.executionStatus === 'failed'
      ? 'var(--error)'
      : data.executionStatus === 'succeeded'
        ? 'var(--success)'
        : 'var(--border-subtle)';

  return (
    <div
      className="min-w-[210px] max-w-[250px] rounded-xl border transition-colors"
      style={{
        backgroundColor: 'var(--bg-surface)',
        borderColor,
        opacity: data.disabled ? 0.55 : 1,
        boxShadow: selected ? '0 0 0 2px var(--accent-muted)' : '0 4px 12px rgba(0,0,0,0.22)',
      }}
    >
      {inputs.map((port, idx) => (
        <Handle
          key={port.id}
          id={port.id}
          type="target"
          position={Position.Left}
          style={{
            top: `${((idx + 1) / (inputs.length + 1)) * 100}%`,
            width: 10,
            height: 10,
            backgroundColor: 'var(--bg-secondary)',
            border: `2px solid ${accentColor}`,
          }}
        />
      ))}

      <div
        className="flex items-center justify-between gap-2 rounded-t-[11px] border-b px-3 py-2"
        style={{
          borderColor: 'var(--border-subtle)',
          backgroundColor: 'var(--bg-secondary)',
        }}
      >
        <div className="flex items-center gap-2 min-w-0">
          <span
            className="h-2.5 w-2.5 shrink-0 rounded-full"
            style={{ backgroundColor: accentColor }}
          />
          <span className="truncate text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
            {data.label || spec?.name || data.nodeType}
          </span>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {data.disabled && <PauseCircle size={13} style={{ color: 'var(--text-secondary)' }} />}
          {hasValidationError && (
            <span title={issues.map((i) => i.message).join('; ')}>
              <AlertCircle size={13} style={{ color: 'var(--error)' }} />
            </span>
          )}
          {data.executionStatus === 'succeeded' && (
            <CheckCircle2 size={14} style={{ color: 'var(--success)' }} />
          )}
          {data.executionStatus === 'failed' && <XCircle size={14} style={{ color: 'var(--error)' }} />}
          {data.executionStatus === 'running' && <Clock size={14} style={{ color: 'var(--accent)' }} />}
        </div>
      </div>

      <div className="px-3 py-2">
        <div className="truncate text-[11px] font-mono" style={{ color: 'var(--text-secondary)' }}>
          {data.nodeType}
        </div>
        {outputs.length > 1 && (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {outputs.map((o) => (
              <span
                key={o.id}
                className="rounded px-1.5 py-0.5 text-[10px]"
                style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)' }}
              >
                {o.label}
              </span>
            ))}
          </div>
        )}
      </div>

      {outputs.map((port, idx) => (
        <Handle
          key={port.id}
          id={port.id}
          type="source"
          position={Position.Right}
          title={port.label}
          style={{
            top: `${((idx + 1) / (outputs.length + 1)) * 100}%`,
            width: 10,
            height: 10,
            backgroundColor: accentColor,
            border: '2px solid var(--bg-secondary)',
          }}
        />
      ))}
    </div>
  );
};
