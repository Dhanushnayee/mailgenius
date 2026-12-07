import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, BellPlus } from 'lucide-react';
import { Button, Input, Modal, Textarea } from '@/components/ui';
import {
  COMMON_IANA_TIMEZONES,
  detectBrowserTimezone,
  extractApiError,
  getDefaultFutureDateTime,
} from '@/constants/phase18';

export default function FollowUpFormModal({
  open = false,
  onClose,
  onSubmit,
  initialValues = null,
  defaultTimezone = '',
}) {
  const [subject, setSubject] = useState('');
  const [recipientEmail, setRecipientEmail] = useState('');
  const [recipientName, setRecipientName] = useState('');
  const [localDate, setLocalDate] = useState('');
  const [localTime, setLocalTime] = useState('');
  const [timezone, setTimezone] = useState('UTC');
  const [priority, setPriority] = useState('medium');
  const [purpose, setPurpose] = useState('');
  const [notes, setNotes] = useState('');
  const [dstFold, setDstFold] = useState(null);
  const [dstCandidates, setDstCandidates] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const timezoneOptions = useMemo(() => {
    const list = new Set([defaultTimezone, detectBrowserTimezone(), ...COMMON_IANA_TIMEZONES].filter(Boolean));
    return Array.from(list);
  }, [defaultTimezone]);

  useEffect(() => {
    if (!open) return;
    const def = getDefaultFutureDateTime(60 * 24);
    setSubject(initialValues?.subject || '');
    setRecipientEmail(initialValues?.recipient_email || '');
    setRecipientName(initialValues?.recipient_name || '');
    setLocalDate(initialValues?.local_date || def.localDate);
    setLocalTime(initialValues?.local_time || def.localTime);
    setTimezone(initialValues?.timezone || defaultTimezone || detectBrowserTimezone() || 'UTC');
    setPriority(initialValues?.priority || 'medium');
    setPurpose(initialValues?.purpose || '');
    setNotes(initialValues?.notes || '');
    setDstFold(null);
    setDstCandidates([]);
    setErrorMsg('');
  }, [open, initialValues, defaultTimezone]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    if (!subject.trim()) {
      setErrorMsg('Subject or reminder title is required.');
      return;
    }
    setSubmitting(true);
    try {
      await onSubmit({
        subject: subject.trim(),
        recipient_email: recipientEmail.trim(),
        recipient_name: recipientName.trim(),
        local_date: localDate,
        local_time: localTime,
        timezone,
        priority,
        purpose: purpose.trim(),
        notes: notes.trim(),
        ...(initialValues?.send_attempt_id ? { send_attempt_id: initialValues.send_attempt_id } : {}),
        ...(initialValues?.gmail_message_id ? { gmail_message_id: initialValues.gmail_message_id } : {}),
        ...(dstFold !== null ? { dst_fold: dstFold } : {}),
      });
      onClose?.();
    } catch (err) {
      const parsed = extractApiError(err, 'Failed to save follow-up reminder.');
      setErrorMsg(parsed.message);
      if (parsed.code === 'dst_ambiguous_time' && Array.isArray(parsed.details?.candidates)) {
        setDstCandidates(parsed.details.candidates);
      } else {
        setDstCandidates([]);
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={submitting ? undefined : onClose}
      title={initialValues?.id ? 'Edit Follow-up Reminder' : 'Create Follow-up Reminder'}
      description="Reminders notify you inside MailGenius when it is time to follow up. They never send emails automatically."
      size="md"
      footer={
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="followup-form"
            size="sm"
            loading={submitting}
            leftIcon={<BellPlus className="h-3.5 w-3.5" />}
          >
            {initialValues?.id ? 'Save Reminder' : 'Create Reminder'}
          </Button>
        </div>
      }
    >
      <form id="followup-form" onSubmit={handleSubmit} className="space-y-3">
        <Input
          label="Subject / Conversation Title"
          placeholder="e.g. Q3 Partnership Proposal"
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          required
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="Recipient Email (optional)"
            type="email"
            placeholder="alex@company.com"
            value={recipientEmail}
            onChange={(e) => setRecipientEmail(e.target.value)}
          />
          <Input
            label="Recipient Name (optional)"
            placeholder="Alex Rivera"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label
              htmlFor="fup-date"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Remind Date
            </label>
            <input
              id="fup-date"
              type="date"
              value={localDate}
              onChange={(e) => setLocalDate(e.target.value)}
              required
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            />
          </div>
          <div>
            <label
              htmlFor="fup-time"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Remind Time
            </label>
            <input
              id="fup-time"
              type="time"
              value={localTime}
              onChange={(e) => setLocalTime(e.target.value)}
              required
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            />
          </div>
          <div>
            <label
              htmlFor="fup-tz"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Timezone
            </label>
            <select
              id="fup-tz"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-sm text-[var(--color-text-primary)]"
            >
              {timezoneOptions.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </div>
        </div>

        {dstCandidates.length > 0 && (
          <div className="space-y-1.5 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-2.5 text-xs">
            <p className="font-semibold text-[var(--color-warning-text)]">
              Choose the DST fall-back occurrence:
            </p>
            {dstCandidates.map((cand) => (
              <label key={cand.dst_fold} className="flex items-center gap-2 text-[var(--color-text-primary)]">
                <input
                  type="radio"
                  name="fup_dst_fold"
                  checked={dstFold === cand.dst_fold}
                  onChange={() => setDstFold(cand.dst_fold)}
                />
                <span>{cand.label}</span>
              </label>
            ))}
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="fup-priority"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Priority
            </label>
            <select
              id="fup-priority"
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>
          <Input
            label="Purpose"
            placeholder="e.g. Check for feedback"
            value={purpose}
            onChange={(e) => setPurpose(e.target.value)}
          />
        </div>

        <Textarea
          label="Private Notes"
          rows={3}
          placeholder="Context to remember when writing your follow-up..."
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />

        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3 py-2 text-xs text-[var(--color-error-text)]"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}
      </form>
    </Modal>
  );
}
