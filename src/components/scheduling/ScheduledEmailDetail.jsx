import { useState } from 'react';
import {
  AlertTriangle,
  CalendarClock,
  Clock,
  Edit3,
  History,
  Paperclip,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Modal,
  Textarea,
} from '@/components/ui';
import { SCHEDULED_STATUS_META, extractApiError } from '@/constants/phase18';

function toPlainPreview(item) {
  if (item?.body_text && item.body_text.trim()) return item.body_text;
  if (!item?.body_html) return '';
  return item.body_html
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/p>/gi, '\n\n')
    .replace(/<[^>]+>/g, '')
    .trim();
}

/**
 * Detail preview, inline edit, cancel confirmation, reconcile, and attempt history pane.
 */
export default function ScheduledEmailDetail({
  item,
  loading = false,
  actionLoading = false,
  onOpenReschedule,
  onSaveEdit,
  onCancel,
  onReconcile,
}) {
  const [editOpen, setEditOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [editSubject, setEditSubject] = useState('');
  const [editBody, setEditBody] = useState('');
  const [editTo, setEditTo] = useState('');
  const [actionFeedback, setActionFeedback] = useState('');

  if (loading) {
    return (
      <Card>
        <CardContent className="p-6 text-sm text-[var(--color-text-muted)]">
          Loading scheduled email details...
        </CardContent>
      </Card>
    );
  }

  if (!item) {
    return (
      <Card>
        <CardContent className="p-6">
          <EmptyState
            icon={CalendarClock}
            title="Select a scheduled email"
            description="Choose an entry on the left to inspect its recipients, UTC and local send time, safe preview, and execution attempt history."
          />
        </CardContent>
      </Card>
    );
  }

  const meta = SCHEDULED_STATUS_META[item.status] || {
    label: item.status_label || item.status,
    variant: 'neutral',
  };

  const openEditModal = () => {
    setEditSubject(item.subject || '');
    setEditBody(toPlainPreview(item));
    setEditTo((item.to_emails || []).join(', '));
    setActionFeedback('');
    setEditOpen(true);
  };

  const handleConfirmEdit = async (e) => {
    e.preventDefault();
    setActionFeedback('');
    const parsedTo = editTo
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      await onSaveEdit(item.id, {
        to_emails: parsedTo,
        subject: editSubject.trim(),
        body_text: editBody,
        body_html: '',
      });
      setEditOpen(false);
    } catch (err) {
      setActionFeedback(extractApiError(err, 'Failed to update scheduled email.').message);
    }
  };

  const handleConfirmCancel = async () => {
    setActionFeedback('');
    try {
      await onCancel(item.id, cancelReason);
      setCancelOpen(false);
      setCancelReason('');
    } catch (err) {
      setActionFeedback(extractApiError(err, 'Could not cancel scheduled email.').message);
      setCancelOpen(false);
    }
  };

  const handleReconcile = async () => {
    setActionFeedback('');
    try {
      await onReconcile(item.id);
    } catch (err) {
      setActionFeedback(extractApiError(err, 'Status reconciliation failed.').message);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <CardTitle as="h2" className="truncate">
                {item.subject || '(No subject)'}
              </CardTitle>
              <CardDescription className="mt-1">
                From <strong className="font-medium text-[var(--color-text-primary)]">{item.sender_email}</strong>
              </CardDescription>
            </div>
            <Badge variant={meta.variant}>{meta.label}</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {actionFeedback && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3 py-2 text-xs text-[var(--color-error-text)]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{actionFeedback}</span>
            </div>
          )}

          {/* Special state banners */}
          {item.status === 'needs_reauthorization' && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]">
              <div className="flex items-start gap-2">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  Gmail account reauthorization is required before this email can be sent. We never
                  silently switch sender accounts.
                </span>
              </div>
              <Button to="/app/integrations/gmail" size="xs" variant="outline">
                Reconnect Gmail
              </Button>
            </div>
          )}

          {item.status === 'outcome_unknown' && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  Gmail send outcome is uncertain after a network timeout. It was NOT retried
                  automatically to prevent duplicate emails.
                </span>
              </div>
              {item.can_reconcile && (
                <Button
                  type="button"
                  size="xs"
                  variant="outline"
                  loading={actionLoading}
                  onClick={handleReconcile}
                  leftIcon={<RefreshCw className="h-3 w-3" />}
                >
                  Check Status (Reconcile)
                </Button>
              )}
            </div>
          )}

          {item.status === 'sent' && (
            <div className="rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-3 py-2 text-xs text-[var(--color-success-text)]">
              Accepted by Gmail API{item.sent_at ? ` at ${item.sent_at}` : ''}. Inbox delivery,
              opens, and reads cannot be independently verified.
            </div>
          )}

          {item.last_error_message && item.status !== 'sent' && (
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
              <span className="font-semibold text-[var(--color-text-primary)]">Last note: </span>
              {item.last_error_message}
            </div>
          )}

          {/* Metadata grid */}
          <dl className="grid grid-cols-1 gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs sm:grid-cols-2">
            <div>
              <dt className="text-[var(--color-text-muted)]">Scheduled Local Time</dt>
              <dd className="mt-0.5 font-medium text-[var(--color-text-primary)]">
                {item.local_label}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--color-text-muted)]">Stored UTC Timestamp</dt>
              <dd className="mt-0.5 font-mono text-[11px] text-[var(--color-text-primary)]">
                {item.scheduled_for_utc}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--color-text-muted)]">To</dt>
              <dd className="mt-0.5 break-all text-[var(--color-text-primary)]">
                {(item.to_emails || []).join(', ') || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--color-text-muted)]">CC / BCC</dt>
              <dd className="mt-0.5 break-all text-[var(--color-text-primary)]">
                {(item.cc_emails || []).length ? `CC: ${item.cc_emails.join(', ')}` : 'No CC'}
                {(item.bcc_emails || []).length
                  ? ` · BCC: ${item.bcc_emails.join(', ')}`
                  : ''}
              </dd>
            </div>
            <div>
              <dt className="text-[var(--color-text-muted)]">Attachments</dt>
              <dd className="mt-0.5 inline-flex items-center gap-1 text-[var(--color-text-primary)]">
                <Paperclip className="h-3 w-3" />
                {item.attachment_count || 0} file(s)
              </dd>
            </div>
            <div>
              <dt className="text-[var(--color-text-muted)]">Worker Attempts</dt>
              <dd className="mt-0.5 text-[var(--color-text-primary)]">
                {item.attempt_count || 0} / {item.max_attempts || 3}
              </dd>
            </div>
          </dl>

          {/* Safe plain-text body preview */}
          <div>
            <h3 className="mb-1.5 text-xs font-semibold text-[var(--color-text-secondary)]">
              Message Preview (Plain-Text Safe View)
            </h3>
            <div className="max-h-56 overflow-y-auto whitespace-pre-wrap rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3 text-sm text-[var(--color-text-primary)]">
              {toPlainPreview(item) || '(Empty body)'}
            </div>
          </div>

          {/* Action buttons */}
          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--color-border)] pt-3">
            {item.can_edit && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={actionLoading}
                onClick={openEditModal}
                leftIcon={<Edit3 className="h-3.5 w-3.5" />}
              >
                Edit Content
              </Button>
            )}
            {item.can_reschedule && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={actionLoading}
                onClick={() => onOpenReschedule(item)}
                leftIcon={<Clock className="h-3.5 w-3.5" />}
              >
                Reschedule
              </Button>
            )}
            {item.can_cancel && (
              <Button
                type="button"
                size="sm"
                variant="danger"
                disabled={actionLoading}
                onClick={() => setCancelOpen(true)}
                leftIcon={<XCircle className="h-3.5 w-3.5" />}
              >
                Cancel Scheduled Send
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Attempt History */}
      <Card>
        <CardHeader>
          <CardTitle as="h3" className="flex items-center gap-2 text-sm">
            <History className="h-4 w-4 text-[var(--color-text-muted)]" />
            Execution History
          </CardTitle>
        </CardHeader>
        <CardContent>
          {!(item.attempts || []).length ? (
            <p className="text-xs text-[var(--color-text-muted)]">
              No background worker attempts recorded yet. Waiting for scheduled send window.
            </p>
          ) : (
            <ul className="space-y-2">
              {item.attempts.map((att) => (
                <li
                  key={att.id}
                  className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--color-text-primary)]">
                      Attempt #{att.attempt_number} · {att.status}
                    </span>
                    <span className="font-mono text-[11px] text-[var(--color-text-muted)]">
                      {att.completed_at || att.started_at}
                    </span>
                  </div>
                  {att.safe_message && (
                    <p className="mt-1 text-[var(--color-text-secondary)]">{att.safe_message}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Inline Edit Modal */}
      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit Scheduled Email"
        description="Edits are only allowed before the background worker starts sending."
        footer={
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setEditOpen(false)}>
              Close
            </Button>
            <Button type="submit" form="edit-scheduled-form" size="sm" loading={actionLoading}>
              Save Changes
            </Button>
          </div>
        }
      >
        <form id="edit-scheduled-form" onSubmit={handleConfirmEdit} className="space-y-3">
          <Input
            label="To (comma-separated emails)"
            value={editTo}
            onChange={(e) => setEditTo(e.target.value)}
            required
          />
          <Input
            label="Subject"
            value={editSubject}
            onChange={(e) => setEditSubject(e.target.value)}
            required
          />
          <Textarea
            label="Message Body (plain text)"
            rows={6}
            value={editBody}
            onChange={(e) => setEditBody(e.target.value)}
            required
          />
        </form>
      </Modal>

      {/* Cancel Confirmation Modal */}
      <Modal
        open={cancelOpen}
        onClose={() => setCancelOpen(false)}
        title="Cancel Scheduled Email?"
        description="This prevents the background worker from sending this email unless it has already entered processing."
        size="sm"
        footer={
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setCancelOpen(false)}>
              Keep Scheduled
            </Button>
            <Button
              type="button"
              variant="danger"
              size="sm"
              loading={actionLoading}
              onClick={handleConfirmCancel}
            >
              Confirm Cancel
            </Button>
          </div>
        }
      >
        <Input
          label="Optional cancellation note"
          placeholder="e.g. Recipient already replied"
          value={cancelReason}
          onChange={(e) => setCancelReason(e.target.value)}
        />
      </Modal>
    </div>
  );
}
