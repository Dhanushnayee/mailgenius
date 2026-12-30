import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, CalendarClock, CheckCircle2, Clock, Paperclip, ShieldCheck } from 'lucide-react';
import { Badge, Button, Checkbox, Modal } from '@/components/ui';
import scheduledEmailService from '@/services/scheduledEmailService';
import {
  COMMON_IANA_TIMEZONES,
  DST_HELP_COPY,
  HONEST_SCHEDULE_DISCLAIMER,
  detectBrowserTimezone,
  extractApiError,
  getDefaultFutureDateTime,
} from '@/constants/phase18';

function stripHtmlForPreview(html = '', plainText = '') {
  if (plainText && plainText.trim()) return plainText.trim();
  if (!html) return '';
  return html
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/p>/gi, '\n\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .trim();
}

/**
 * Reusable Schedule Send modal supporting both ComposeEmail and FollowUp scheduling.
 * Handles explicit confirmation, IANA timezone selection, future checks, and server-side
 * DST spring-forward/fall-back guidance (including explicit dst_fold selection).
 */
export default function ScheduleSendModal({
  open = false,
  onClose,
  onScheduled,
  draftId = null,
  senderConnectionId = null,
  senderEmail = '',
  toEmails = [],
  ccEmails = [],
  bccEmails = [],
  subject = '',
  bodyHtml = '',
  bodyText = '',
  attachmentIds = [],
  attachmentCount = 0,
  defaultTimezone = '',
  mode = 'create',
  existingScheduledId = null,
  initialDate = '',
  initialTime = '',
  onRescheduleSubmit = null,
}) {
  const [localDate, setLocalDate] = useState('');
  const [localTime, setLocalTime] = useState('');
  const [timezone, setTimezone] = useState('UTC');
  const [dstFold, setDstFold] = useState(null);
  const [dstCandidates, setDstCandidates] = useState([]);
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [suggestedAfterGap, setSuggestedAfterGap] = useState('');

  const timezoneOptions = useMemo(() => {
    const detected = detectBrowserTimezone();
    const list = new Set([defaultTimezone, detected, ...COMMON_IANA_TIMEZONES].filter(Boolean));
    return Array.from(list);
  }, [defaultTimezone]);

  useEffect(() => {
    if (!open) return;
    const defaults = getDefaultFutureDateTime(60);
    setLocalDate(initialDate || defaults.localDate);
    setLocalTime(initialTime || defaults.localTime);
    setTimezone(defaultTimezone || detectBrowserTimezone() || 'UTC');
    setDstFold(null);
    setDstCandidates([]);
    setSuggestedAfterGap('');
    setConfirmed(mode === 'reschedule');
    setErrorMsg('');
  }, [open, initialDate, initialTime, defaultTimezone, mode]);

  const previewText = useMemo(() => stripHtmlForPreview(bodyHtml, bodyText), [bodyHtml, bodyText]);
  const totalAttachments = attachmentCount || attachmentIds.length;
  const isReschedule = mode === 'reschedule';

  const applyQuickPreset = (minutesFromNow) => {
    const next = getDefaultFutureDateTime(minutesFromNow);
    setLocalDate(next.localDate);
    setLocalTime(next.localTime);
    setDstFold(null);
    setDstCandidates([]);
    setSuggestedAfterGap('');
    setErrorMsg('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');

    if (!localDate || !localTime) {
      setErrorMsg('Please select both a date and time.');
      return;
    }

    if (!isReschedule) {
      if (!toEmails.length) {
        setErrorMsg('Add at least one recipient in the To field before scheduling.');
        return;
      }
      if (!subject.trim()) {
        setErrorMsg('Add a subject line before scheduling.');
        return;
      }
      if (!previewText) {
        setErrorMsg('Write an email message before scheduling.');
        return;
      }
      if (!confirmed) {
        setErrorMsg('Please check the confirmation box before scheduling this email.');
        return;
      }
    }

    // Lightweight client check when timezone matches local browser zone
    if (timezone === detectBrowserTimezone()) {
      const candidate = new Date(`${localDate}T${localTime}:00`);
      if (!Number.isNaN(candidate.getTime()) && candidate.getTime() <= Date.now()) {
        setErrorMsg('Scheduled date and time must be strictly in the future.');
        return;
      }
    }

    setSubmitting(true);
    try {
      const timePayload = {
        local_date: localDate,
        local_time: localTime,
        timezone,
        ...(dstFold !== null ? { dst_fold: dstFold } : {}),
      };

      let result;
      if (isReschedule && onRescheduleSubmit) {
        result = await onRescheduleSubmit(existingScheduledId, timePayload);
      } else if (isReschedule && existingScheduledId) {
        result = await scheduledEmailService.reschedule(existingScheduledId, timePayload);
      } else {
        result = await scheduledEmailService.create({
          draft_id: draftId || null,
          sender_connection_id: senderConnectionId || null,
          from_email: senderEmail || '',
          to_emails: toEmails,
          cc_emails: ccEmails,
          bcc_emails: bccEmails,
          subject: subject.trim(),
          body_html: bodyHtml,
          body_text: bodyText || previewText,
          attachment_ids: attachmentIds,
          confirmed: true,
          ...timePayload,
        });
      }
      onScheduled?.(result);
      onClose?.();
    } catch (err) {
      const parsed = extractApiError(err, 'Could not schedule this email.');
      setErrorMsg(parsed.message);
      if (parsed.code === 'dst_ambiguous_time' && Array.isArray(parsed.details?.candidates)) {
        setDstCandidates(parsed.details.candidates);
      } else {
        setDstCandidates([]);
      }
      if (parsed.code === 'dst_nonexistent_time' && parsed.details?.suggested_after_gap) {
        setSuggestedAfterGap(parsed.details.suggested_after_gap);
      } else {
        setSuggestedAfterGap('');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={submitting ? undefined : onClose}
      title={isReschedule ? 'Reschedule Email' : 'Schedule Send'}
      description={
        isReschedule
          ? 'Pick a new future date, time, and IANA timezone. Stored in UTC.'
          : 'Review recipients, sender account, and content carefully before confirming scheduled Gmail sending.'
      }
      size="lg"
      footer={
        <div className="flex flex-wrap items-center justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="schedule-send-form"
            size="sm"
            loading={submitting}
            disabled={!isReschedule && !confirmed}
            leftIcon={<CalendarClock className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            {isReschedule ? 'Confirm New Time' : 'Confirm Schedule Send'}
          </Button>
        </div>
      }
    >
      <form id="schedule-send-form" onSubmit={handleSubmit} className="space-y-4">
        {/* Quick presets */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[var(--color-text-secondary)]">Quick pick:</span>
          <Button type="button" size="xs" variant="outline" onClick={() => applyQuickPreset(60)}>
            In 1 hour
          </Button>
          <Button type="button" size="xs" variant="outline" onClick={() => applyQuickPreset(240)}>
            In 4 hours
          </Button>
          <Button type="button" size="xs" variant="outline" onClick={() => applyQuickPreset(60 * 24)}>
            Tomorrow
          </Button>
          <Button type="button" size="xs" variant="outline" onClick={() => applyQuickPreset(60 * 24 * 3)}>
            In 3 days
          </Button>
        </div>

        {/* Date / Time / IANA Timezone */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label
              htmlFor="schedule-local-date"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Send Date
            </label>
            <input
              id="schedule-local-date"
              type="date"
              value={localDate}
              onChange={(e) => {
                setLocalDate(e.target.value);
                setDstFold(null);
                setDstCandidates([]);
              }}
              required
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
            />
          </div>
          <div>
            <label
              htmlFor="schedule-local-time"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Send Time (24h)
            </label>
            <input
              id="schedule-local-time"
              type="time"
              value={localTime}
              onChange={(e) => {
                setLocalTime(e.target.value);
                setDstFold(null);
                setDstCandidates([]);
              }}
              required
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
            />
          </div>
          <div>
            <label
              htmlFor="schedule-timezone"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              IANA Timezone
            </label>
            <select
              id="schedule-timezone"
              value={timezone}
              onChange={(e) => {
                setTimezone(e.target.value);
                setDstFold(null);
                setDstCandidates([]);
              }}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
            >
              {timezoneOptions.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </div>
        </div>

        <p className="flex items-start gap-1.5 text-xs text-[var(--color-text-muted)]">
          <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{DST_HELP_COPY}</span>
        </p>

        {/* Server DST Ambiguous Fall-Back Candidate Picker */}
        {dstCandidates.length > 0 && (
          <div
            role="alert"
            className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
          >
            <p className="font-semibold">
              Ambiguous Daylight Saving Time detected — choose the exact occurrence:
            </p>
            <div className="space-y-1.5">
              {dstCandidates.map((cand) => (
                <label
                  key={cand.dst_fold}
                  className="flex cursor-pointer items-center gap-2 rounded-[var(--radius-sm)] border border-[var(--color-warning-border)] bg-[var(--color-surface)] px-2.5 py-1.5 text-[var(--color-text-primary)]"
                >
                  <input
                    type="radio"
                    name="dst_fold"
                    checked={dstFold === cand.dst_fold}
                    onChange={() => setDstFold(cand.dst_fold)}
                  />
                  <span>{cand.label}</span>
                  <span className="ml-auto font-mono text-[11px] text-[var(--color-text-muted)]">
                    {cand.utc_iso}
                  </span>
                </label>
              ))}
            </div>
          </div>
        )}

        {/* Server DST Nonexistent Spring-Forward Suggestion */}
        {suggestedAfterGap && (
          <div className="flex items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3 py-2 text-xs text-[var(--color-warning-text)]">
            <span>Suggested next valid local time after DST spring-forward: {suggestedAfterGap}</span>
            <Button
              type="button"
              size="xs"
              variant="outline"
              onClick={() => {
                const [d, t] = suggestedAfterGap.split(' ');
                if (d) setLocalDate(d);
                if (t) setLocalTime(t);
                setSuggestedAfterGap('');
                setErrorMsg('');
              }}
            >
              Use {suggestedAfterGap.split(' ')[1]}
            </Button>
          </div>
        )}

        {/* Complete Email Review Preview (Create mode) */}
        {!isReschedule && (
          <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-border)] pb-2">
              <span className="font-semibold text-[var(--color-text-primary)]">
                Scheduled Email Summary
              </span>
              {totalAttachments > 0 && (
                <Badge variant="neutral" icon={<Paperclip className="h-3 w-3" />}>
                  {totalAttachments} attachment{totalAttachments === 1 ? '' : 's'}
                </Badge>
              )}
            </div>
            <div className="grid grid-cols-1 gap-1 text-[var(--color-text-secondary)]">
              <div>
                <span className="font-medium text-[var(--color-text-primary)]">From: </span>
                {senderEmail || 'Connected verified Gmail account'}
              </div>
              <div>
                <span className="font-medium text-[var(--color-text-primary)]">To: </span>
                {toEmails.length ? toEmails.join(', ') : 'No recipients'}
              </div>
              {ccEmails.length > 0 && (
                <div>
                  <span className="font-medium text-[var(--color-text-primary)]">CC: </span>
                  {ccEmails.join(', ')}
                </div>
              )}
              {bccEmails.length > 0 && (
                <div>
                  <span className="font-medium text-[var(--color-text-primary)]">BCC: </span>
                  {bccEmails.join(', ')} (hidden from other recipients)
                </div>
              )}
              <div>
                <span className="font-medium text-[var(--color-text-primary)]">Subject: </span>
                {subject || '(No subject)'}
              </div>
            </div>
            <div className="max-h-32 overflow-y-auto whitespace-pre-wrap rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] p-2.5 text-xs text-[var(--color-text-primary)]">
              {previewText || '(Empty body)'}
            </div>
          </div>
        )}

        {/* Honest delivery disclosure */}
        <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-primary)]" />
          <span>{HONEST_SCHEDULE_DISCLAIMER}</span>
        </div>

        {/* Explicit user confirmation checkbox */}
        {!isReschedule && (
          <Checkbox
            id="confirm-schedule-send"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
            label="I have reviewed the sender account, recipients, subject, attachments, body, and scheduled time, and authorize MailGenius to send this email via Gmail at the scheduled time."
          />
        )}

        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3 py-2 text-xs text-[var(--color-error-text)]"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {isReschedule && (
          <p className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
            <CheckCircle2 className="h-3.5 w-3.5 text-[var(--color-success-text)]" />
            The original idempotency key is preserved so duplicate sends cannot occur.
          </p>
        )}
      </form>
    </Modal>
  );
}
