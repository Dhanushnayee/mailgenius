import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  BellPlus,
  BellRing,
  CalendarClock,
  CheckCircle2,
  Clock,
  Edit3,
  ExternalLink,
  Search,
  Sparkles,
  Workflow,
  XCircle,
} from 'lucide-react';
import PageHeader from '@/components/layout/PageHeader';
import FollowUpFormModal from '@/components/followups/FollowUpFormModal';
import FollowUpAIDraftModal from '@/components/followups/FollowUpAIDraftModal';
import ScheduleSendModal from '@/components/scheduling/ScheduleSendModal';
import { Badge, Button, Card, CardContent, EmptyState } from '@/components/ui';
import { useFollowUps } from '@/hooks/useFollowUps';
import { useUserProfile } from '@/hooks/useUserProfile';
import {
  FOLLOWUP_PRIORITY_META,
  FOLLOWUP_SECTIONS,
  FOLLOWUP_SOURCE_LABELS,
  extractApiError,
} from '@/constants/phase18';
import { cn } from '@/utils/cn';

/**
 * Module B — Follow-up Reminders & AI Follow-up Suggestions (/app/follow-ups).
 */
export default function FollowUpsPage() {
  const { profile, preferences } = useUserProfile();
  const activeTimezone = profile?.timezone || preferences?.timezone || 'UTC';
  const {
    filters,
    setFilters,
    items,
    counts,
    loading,
    actionLoadingId,
    error,
    setError,
    createFollowUp,
    updateFollowUp,
    completeFollowUp,
    snoozeFollowUp,
    cancelFollowUp,
  } = useFollowUps();

  const [formOpen, setFormOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [aiTarget, setAiTarget] = useState(null);
  const [scheduleDraft, setScheduleDraft] = useState(null);
  const [banner, setBanner] = useState('');

  const handleAction = async (fn, successMsg) => {
    setError('');
    try {
      await fn();
      setBanner(successMsg);
    } catch (err) {
      setError(extractApiError(err, 'Action failed.').message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Follow-ups"
        description="Track reply reminders across sent emails, synced Gmail messages, and manual tasks. Reminders never auto-send emails."
        breadcrumbs={[{ label: 'Productivity' }, { label: 'Follow-ups' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              to="/app/email/scheduled"
              variant="outline"
              size="sm"
              leftIcon={<CalendarClock className="h-3.5 w-3.5" />}
            >
              Scheduled Emails
            </Button>
            <Button
              to="/app/automation"
              variant="outline"
              size="sm"
              leftIcon={<Workflow className="h-3.5 w-3.5" />}
            >
              Automations
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setEditingItem(null);
                setFormOpen(true);
              }}
              leftIcon={<BellPlus className="h-3.5 w-3.5" />}
            >
              New Reminder
            </Button>
          </div>
        }
      />

      {/* Section tabs with real DB counts */}
      <nav aria-label="Follow-up sections" className="overflow-x-auto">
        <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          {FOLLOWUP_SECTIONS.map((sec) => {
            const active = filters.section === sec.key;
            const count = counts[sec.key] ?? 0;
            return (
              <button
                key={sec.key}
                type="button"
                onClick={() => setFilters((prev) => ({ ...prev, section: sec.key }))}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  active
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                <span>{sec.label}</span>
                <span className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[10px] font-semibold">
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </nav>

      {banner && (
        <div
          role="status"
          className="flex items-center justify-between rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-3.5 py-2 text-xs text-[var(--color-success-text)]"
        >
          <span>{banner}</span>
          <button type="button" onClick={() => setBanner('')} className="underline">
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3.5 py-2 text-xs text-[var(--color-error-text)]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Search & priority filters */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-3.5">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <input
              type="search"
              aria-label="Search follow-ups"
              placeholder="Search by subject, recipient, or purpose..."
              value={filters.search}
              onChange={(e) => setFilters((prev) => ({ ...prev, search: e.target.value }))}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] pl-8 pr-3 text-sm text-[var(--color-text-primary)]"
            />
          </div>
          <select
            aria-label="Filter by priority"
            value={filters.priority}
            onChange={(e) => setFilters((prev) => ({ ...prev, priority: e.target.value }))}
            className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
          >
            <option value="all">All priorities</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </CardContent>
      </Card>

      {/* Reminder cards */}
      {loading ? (
        <Card>
          <CardContent className="p-6 text-center text-sm text-[var(--color-text-muted)]">
            Loading follow-up reminders...
          </CardContent>
        </Card>
      ) : !items.length ? (
        <EmptyState
          icon={BellRing}
          title="No follow-up reminders in this view"
          description="Create a manual reminder or add one from a sent email or synced Gmail thread. Reminders are strictly alerts — they never send emails automatically."
          action={
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setEditingItem(null);
                setFormOpen(true);
              }}
            >
              Create Follow-up Reminder
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const prioMeta = FOLLOWUP_PRIORITY_META[item.priority] || {
              label: item.priority,
              variant: 'neutral',
            };
            const busy = actionLoadingId === item.id;
            const isTerminal = item.status === 'completed' || item.status === 'cancelled';
            const relatedLink = item.send_attempt_id
              ? `/app/email/sent/${item.send_attempt_id}`
              : item.gmail_thread_id
                ? `/app/inbox/threads/${item.gmail_thread_id}`
                : item.gmail_message_id
                  ? `/app/inbox/${item.gmail_message_id}`
                  : null;

            return (
              <Card key={item.id}>
                <CardContent className="space-y-3 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                          {item.subject}
                        </h2>
                        <Badge variant={prioMeta.variant}>{prioMeta.label}</Badge>
                        <Badge
                          variant={
                            item.bucket === 'overdue'
                              ? 'error'
                              : item.status === 'completed'
                                ? 'success'
                                : 'neutral'
                          }
                        >
                          {item.bucket === 'overdue' ? 'Overdue' : item.status}
                        </Badge>
                      </div>
                      <p className="text-xs text-[var(--color-text-secondary)]">
                        {item.recipient_name || item.recipient_email
                          ? `${item.recipient_name ? `${item.recipient_name} ` : ''}${item.recipient_email ? `<${item.recipient_email}>` : ''}`
                          : 'No recipient linked'}{' '}
                        ·{' '}
                        <span className="text-[var(--color-text-muted)]">
                          {FOLLOWUP_SOURCE_LABELS[item.source_type] || item.source_label}
                        </span>
                      </p>
                    </div>
                    <div className="text-right text-xs text-[var(--color-text-secondary)]">
                      <p className="inline-flex items-center gap-1 font-medium text-[var(--color-text-primary)]">
                        <Clock className="h-3.5 w-3.5" />
                        {item.local_label || item.remind_at_utc}
                      </p>
                      {item.snooze_count > 0 && (
                        <p className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">
                          Snoozed {item.snooze_count}x · Original: {item.original_local_label || item.original_remind_at_utc}
                        </p>
                      )}
                    </div>
                  </div>

                  {(item.purpose || item.notes) && (
                    <div className="rounded-[var(--radius-sm)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
                      {item.purpose && (
                        <p>
                          <strong className="text-[var(--color-text-primary)]">Purpose: </strong>
                          {item.purpose}
                        </p>
                      )}
                      {item.notes && <p className="mt-1 whitespace-pre-wrap">{item.notes}</p>}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2 border-t border-[var(--color-border)] pt-2.5">
                    {!isTerminal && (
                      <>
                        <Button
                          type="button"
                          size="xs"
                          variant="outline"
                          disabled={busy}
                          onClick={() => setAiTarget(item)}
                          leftIcon={<Sparkles className="h-3 w-3" />}
                        >
                          AI Follow-up Draft
                        </Button>
                        <Button
                          type="button"
                          size="xs"
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            handleAction(
                              () => completeFollowUp(item.id),
                              'Follow-up marked completed.',
                            )
                          }
                          leftIcon={<CheckCircle2 className="h-3 w-3" />}
                        >
                          Complete
                        </Button>
                        <Button
                          type="button"
                          size="xs"
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            handleAction(
                              () => snoozeFollowUp(item.id, { snooze_hours: 24 }),
                              'Snoozed for 24 hours (original reminder time preserved).',
                            )
                          }
                          leftIcon={<Clock className="h-3 w-3" />}
                        >
                          Snooze 24h
                        </Button>
                        <Button
                          type="button"
                          size="xs"
                          variant="ghost"
                          disabled={busy}
                          onClick={() => {
                            setEditingItem(item);
                            setFormOpen(true);
                          }}
                          leftIcon={<Edit3 className="h-3 w-3" />}
                        >
                          Edit
                        </Button>
                        <Button
                          type="button"
                          size="xs"
                          variant="ghost"
                          disabled={busy}
                          onClick={() =>
                            handleAction(() => cancelFollowUp(item.id), 'Follow-up cancelled.')
                          }
                          leftIcon={<XCircle className="h-3 w-3" />}
                        >
                          Cancel
                        </Button>
                      </>
                    )}
                    {relatedLink && (
                      <Link
                        to={relatedLink}
                        className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
                      >
                        Open related email
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <FollowUpFormModal
        open={formOpen}
        onClose={() => {
          setFormOpen(false);
          setEditingItem(null);
        }}
        initialValues={editingItem}
        defaultTimezone={activeTimezone}
        onSubmit={async (payload) => {
          if (editingItem?.id) {
            await updateFollowUp(editingItem.id, payload);
            setBanner('Follow-up reminder updated.');
          } else {
            await createFollowUp(payload);
            setBanner('Follow-up reminder created.');
          }
        }}
      />

      <FollowUpAIDraftModal
        open={Boolean(aiTarget)}
        onClose={() => setAiTarget(null)}
        followup={aiTarget}
        onScheduleDraft={(draft) => setScheduleDraft(draft)}
      />

      <ScheduleSendModal
        open={Boolean(scheduleDraft)}
        onClose={() => setScheduleDraft(null)}
        toEmails={scheduleDraft?.toEmails || []}
        subject={scheduleDraft?.subject || ''}
        bodyText={scheduleDraft?.bodyText || ''}
        defaultTimezone={activeTimezone}
        onScheduled={async (scheduled) => {
          if (scheduleDraft?.followup?.id && scheduled?.id) {
            try {
              await updateFollowUp(scheduleDraft.followup.id, {
                scheduled_email_id: scheduled.id,
              });
            } catch {
              // ignore linking error
            }
          }
          setBanner('Follow-up email scheduled for review-confirmed Gmail sending.');
        }}
      />
    </div>
  );
}
