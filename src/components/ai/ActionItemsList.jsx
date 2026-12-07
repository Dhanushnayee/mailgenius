import { useState } from 'react';
import { Calendar, Check, CheckSquare, Copy, User } from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import { useToast } from '@/hooks/useToast';

/**
 * Displays extracted action items with owner, due date, and status ONLY when explicitly stated.
 */
export default function ActionItemsList({ items = [] }) {
  const { showToast } = useToast();
  const [copied, setCopied] = useState(false);

  if (!Array.isArray(items) || items.length === 0) {
    return (
      <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-3 text-xs text-[var(--color-text-muted)]">
        No explicit action items were identified in this email.
      </div>
    );
  }

  const handleCopyActionItems = async () => {
    const formatted = items
      .map((item, idx) => {
        const meta = [
          item.owner ? `Owner: ${item.owner}` : null,
          item.due_date ? `Due: ${item.due_date}` : null,
          item.status ? `Status: ${item.status}` : null,
        ]
          .filter(Boolean)
          .join(' | ');
        return `${idx + 1}. ${item.description}${meta ? ` (${meta})` : ''}`;
      })
      .join('\n');

    try {
      await navigator.clipboard.writeText(formatted);
      setCopied(true);
      showToast({
        title: 'Action items copied',
        description: `${items.length} action item${items.length === 1 ? '' : 's'} copied to clipboard.`,
        variant: 'success',
        duration: 2000,
      });
      setTimeout(() => setCopied(false), 2000);
    } catch {
      showToast({
        title: 'Copy failed',
        description: 'Please copy the action items manually.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="space-y-2.5" data-testid="summary-action-items">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">
          <CheckSquare className="h-3.5 w-3.5 text-[var(--color-primary)]" aria-hidden="true" />
          <span>Action Items ({items.length})</span>
        </h4>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={handleCopyActionItems}
          leftIcon={
            copied ? (
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )
          }
        >
          {copied ? 'Copied Action Items' : 'Copy Action Items'}
        </Button>
      </div>

      <ul className="space-y-2">
        {items.map((item, index) => (
          <li
            key={index}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3"
          >
            <p className="text-sm font-medium text-[var(--color-text-primary)]">
              {item.description}
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[var(--color-text-muted)]">
              {item.owner && (
                <span className="inline-flex items-center gap-1">
                  <User className="h-3 w-3" aria-hidden="true" />
                  <span>Owner: {item.owner}</span>
                </span>
              )}
              {item.due_date && (
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3 w-3" aria-hidden="true" />
                  <span>Due: {item.due_date}</span>
                </span>
              )}
              {item.status && <Badge variant="neutral">{item.status}</Badge>}
              {!item.owner && !item.due_date && !item.status && (
                <span>No explicit owner or deadline stated</span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
