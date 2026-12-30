import { History } from 'lucide-react';
import { Badge, Modal } from '@/components/ui';
import { AUTOMATION_EXECUTION_STATUS_META } from '@/constants/phase18';

export default function AutomationExecutionHistory({
  open = false,
  onClose,
  automationName = '',
  executions = [],
  loading = false,
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Execution History${automationName ? ` — ${automationName}` : ''}`}
      description="Idempotent execution logs with sensitive payloads redacted."
      size="lg"
    >
      {loading ? (
        <p className="py-6 text-center text-sm text-[var(--color-text-muted)]">
          Loading execution history...
        </p>
      ) : !executions.length ? (
        <div className="flex flex-col items-center justify-center py-8 text-center">
          <History className="h-7 w-7 text-[var(--color-text-muted)]" />
          <p className="mt-2 text-sm font-medium text-[var(--color-text-primary)]">
            No executions recorded yet
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            Run this rule manually or wait for its trigger event to fire.
          </p>
        </div>
      ) : (
        <ul className="max-h-96 space-y-2 overflow-y-auto">
          {executions.map((ex) => {
            const meta = AUTOMATION_EXECUTION_STATUS_META[ex.status] || {
              label: ex.status,
              variant: 'neutral',
            };
            return (
              <li
                key={ex.id}
                className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant={meta.variant}>{meta.label}</Badge>
                    <span className="font-medium text-[var(--color-text-primary)]">
                      {ex.trigger_type} → {ex.action_type}
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-[var(--color-text-muted)]">
                    {ex.completed_at || ex.started_at}
                  </span>
                </div>
                {ex.safe_message && (
                  <p className="mt-1.5 text-[var(--color-text-secondary)]">{ex.safe_message}</p>
                )}
                {ex.related_object_type && ex.related_object_id && (
                  <p className="mt-1 font-mono text-[11px] text-[var(--color-text-muted)]">
                    Linked {ex.related_object_type}: {ex.related_object_id}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Modal>
  );
}
