import { useMemo } from 'react';
import { Calendar, CalendarClock, Paperclip } from 'lucide-react';
import { Badge, EmptyState, Button } from '@/components/ui';
import { SCHEDULED_STATUS_META } from '@/constants/phase18';
import { cn } from '@/utils/cn';

function ScheduledRow({ item, isSelected, onSelect }) {
  const meta = SCHEDULED_STATUS_META[item.status] || {
    label: item.status_label || item.status,
    variant: 'neutral',
  };
  return (
    <button
      type="button"
      onClick={() => onSelect(item.id)}
      className={cn(
        'w-full rounded-[var(--radius-md)] border p-3.5 text-left transition-colors',
        isSelected
          ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)]/40'
          : 'border-[var(--color-border)] bg-[var(--color-surface)] hover:bg-[var(--color-surface-hover)]',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="truncate text-sm font-semibold text-[var(--color-text-primary)]">
          {item.subject || '(No subject)'}
        </p>
        <Badge variant={meta.variant}>{meta.label}</Badge>
      </div>
      <p className="mt-1 truncate text-xs text-[var(--color-text-secondary)]">
        To: {(item.to_emails || []).join(', ') || '—'}
        {item.bcc_count > 0 ? ` · +${item.bcc_count} BCC` : ''}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[var(--color-text-muted)]">
        <span className="inline-flex items-center gap-1">
          <CalendarClock className="h-3.5 w-3.5" />
          {item.local_label || item.scheduled_for_utc}
        </span>
        {item.attachment_count > 0 && (
          <span className="inline-flex items-center gap-1">
            <Paperclip className="h-3 w-3" />
            {item.attachment_count}
          </span>
        )}
      </div>
    </button>
  );
}

/**
 * Renders scheduled emails in either flat list view or grouped calendar-date view.
 */
export default function ScheduledEmailList({
  items = [],
  viewMode = 'list',
  selectedId = null,
  onSelect,
}) {
  const groupedByDate = useMemo(() => {
    const groups = new Map();
    for (const item of items) {
      const key = item.local_date || (item.scheduled_for_utc || '').slice(0, 10) || 'Unscheduled';
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    }
    return Array.from(groups.entries());
  }, [items]);

  if (!items.length) {
    return (
      <EmptyState
        icon={CalendarClock}
        title="No scheduled emails found"
        description="Schedule an email from Compose Email using your connected Gmail account. Scheduled items appear here with their exact IANA timezone and UTC status."
        action={
          <Button to="/app/email/compose" size="sm">
            Compose Email
          </Button>
        }
      />
    );
  }

  if (viewMode === 'calendar') {
    return (
      <div className="space-y-4">
        {groupedByDate.map(([dateKey, dayItems]) => (
          <section key={dateKey} className="space-y-2">
            <div className="flex items-center gap-2 border-b border-[var(--color-border)] pb-1.5">
              <Calendar className="h-3.5 w-3.5 text-[var(--color-primary)]" />
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">
                {dateKey}
              </h3>
              <span className="text-[11px] text-[var(--color-text-muted)]">
                ({dayItems.length})
              </span>
            </div>
            <div className="space-y-2">
              {dayItems.map((item) => (
                <ScheduledRow
                  key={item.id}
                  item={item}
                  isSelected={selectedId === item.id}
                  onSelect={onSelect}
                />
              ))}
            </div>
          </section>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {items.map((item) => (
        <ScheduledRow
          key={item.id}
          item={item}
          isSelected={selectedId === item.id}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
