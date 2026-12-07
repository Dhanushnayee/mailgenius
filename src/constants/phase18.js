/**
 * Phase 18 shared constants, honest status labels, timezone catalog, and automation catalogs.
 */

export const SCHEDULED_STATUS_META = {
  scheduled: { label: 'Scheduled', variant: 'info' },
  processing: { label: 'Sending via Gmail', variant: 'warning' },
  sent: { label: 'Accepted by Gmail', variant: 'success' },
  failed: { label: 'Failed', variant: 'error' },
  cancelled: { label: 'Cancelled', variant: 'neutral' },
  needs_reauthorization: { label: 'Needs Reauthorization', variant: 'warning' },
  outcome_unknown: { label: 'Outcome Uncertain', variant: 'warning' },
};

export const SCHEDULED_STATUS_FILTER_OPTIONS = [
  { value: 'all', label: 'All statuses' },
  { value: 'scheduled', label: 'Scheduled' },
  { value: 'processing', label: 'Sending via Gmail' },
  { value: 'sent', label: 'Accepted by Gmail' },
  { value: 'failed', label: 'Failed' },
  { value: 'needs_reauthorization', label: 'Needs Reauthorization' },
  { value: 'outcome_unknown', label: 'Outcome Uncertain' },
  { value: 'cancelled', label: 'Cancelled' },
];

export const FOLLOWUP_SECTIONS = [
  { key: 'all', label: 'All' },
  { key: 'overdue', label: 'Overdue' },
  { key: 'today', label: 'Today' },
  { key: 'upcoming', label: 'Upcoming' },
  { key: 'snoozed', label: 'Snoozed' },
  { key: 'completed', label: 'Completed' },
];

export const FOLLOWUP_PRIORITY_META = {
  low: { label: 'Low', variant: 'neutral' },
  medium: { label: 'Medium', variant: 'info' },
  high: { label: 'High', variant: 'warning' },
  urgent: { label: 'Urgent', variant: 'error' },
};

export const FOLLOWUP_SOURCE_LABELS = {
  mailgenius_sent: 'Sent via MailGenius',
  gmail_imported_sent: 'Synced Gmail Sent',
  gmail_received: 'Synced Gmail Received',
  manual: 'Manual Reminder',
};

export const FOLLOWUP_OBJECTIVES = [
  { value: 'polite_reminder', label: 'Polite Reminder' },
  { value: 'professional_followup', label: 'Professional Follow-up' },
  { value: 'meeting_followup', label: 'Meeting Follow-up' },
  { value: 'proposal_followup', label: 'Proposal Follow-up' },
  { value: 'no_response', label: 'No Response Check-in' },
  { value: 'thank_you', label: 'Thank You Follow-up' },
  { value: 'custom', label: 'Custom Follow-up' },
];

export const FOLLOWUP_TONES = [
  { value: 'professional', label: 'Professional' },
  { value: 'friendly', label: 'Friendly' },
  { value: 'concise', label: 'Concise' },
  { value: 'formal', label: 'Formal' },
  { value: 'warm', label: 'Warm' },
  { value: 'direct', label: 'Direct' },
];

export const FOLLOWUP_LENGTHS = [
  { value: 'short', label: 'Short' },
  { value: 'medium', label: 'Medium' },
  { value: 'detailed', label: 'Detailed' },
];

export const AUTOMATION_STATUS_META = {
  active: { label: 'Active', variant: 'success' },
  paused: { label: 'Paused', variant: 'neutral' },
  needs_approval: { label: 'Needs Send Approval', variant: 'warning' },
};

export const AUTOMATION_EXECUTION_STATUS_META = {
  running: { label: 'Running', variant: 'info' },
  succeeded: { label: 'Succeeded', variant: 'success' },
  skipped: { label: 'Skipped', variant: 'neutral' },
  blocked_approval: { label: 'Blocked: Approval Required', variant: 'warning' },
  blocked_loop: { label: 'Blocked: Loop Prevented', variant: 'warning' },
  blocked_quota: { label: 'Blocked: Daily Quota', variant: 'warning' },
  failed: { label: 'Failed', variant: 'error' },
};

export const AUTOMATION_TRIGGERS = [
  {
    type: 'manual_run',
    label: 'Manual Run',
    available: true,
    description: 'Run only when you click Run Now.',
  },
  {
    type: 'scheduled_datetime',
    label: 'Scheduled Date & Time',
    available: true,
    description: 'Trigger once at a chosen date and time in your selected IANA timezone.',
  },
  {
    type: 'followup_due',
    label: 'Follow-up Reminder Becomes Due',
    available: true,
    description: 'Trigger when a follow-up reminder reaches its due time.',
  },
  {
    type: 'scheduled_email_terminal_state',
    label: 'Scheduled Email Reaches Final Status',
    available: true,
    description: 'Trigger after a scheduled email is accepted by Gmail, fails, needs reauthorization, or is uncertain.',
  },
  {
    type: 'gmail_sync_completed',
    label: 'Gmail Sync Completed',
    available: true,
    description: 'Trigger after a Phase 15 Gmail inbox synchronization finishes.',
  },
  {
    type: 'gmail_realtime_push',
    label: 'Instant Gmail Incoming Email (Webhook) — Unavailable',
    available: false,
    description: 'Real-time Gmail Pub/Sub webhooks are not configured. Use Gmail Sync Completed instead.',
  },
];

export const AUTOMATION_CONDITION_FIELDS = [
  { value: 'subject_contains', label: 'Subject contains text' },
  { value: 'recipient_equals', label: 'Recipient email equals' },
  { value: 'followup_status_in', label: 'Follow-up status is' },
  { value: 'scheduled_email_status_in', label: 'Scheduled email status is' },
  { value: 'priority_in', label: 'Follow-up priority is' },
];

export const AUTOMATION_ACTIONS = [
  {
    type: 'send_in_app_notification',
    label: 'Send in-app notification',
    requiresSendApproval: false,
  },
  {
    type: 'create_followup_reminder',
    label: 'Create follow-up reminder',
    requiresSendApproval: false,
  },
  {
    type: 'snooze_followup',
    label: 'Snooze follow-up reminder',
    requiresSendApproval: false,
  },
  {
    type: 'create_compose_draft',
    label: 'Create internal Compose draft',
    requiresSendApproval: false,
  },
  {
    type: 'generate_ai_followup_suggestion',
    label: 'Generate AI follow-up draft suggestion',
    requiresSendApproval: false,
  },
  {
    type: 'create_scheduled_email',
    label: 'Queue scheduled email (requires explicit send approval)',
    requiresSendApproval: true,
  },
];

export const COMMON_IANA_TIMEZONES = [
  'UTC',
  'Asia/Kolkata',
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Europe/Paris',
  'Asia/Singapore',
  'Asia/Tokyo',
  'Asia/Dubai',
  'Australia/Sydney',
  'Pacific/Auckland',
];

export const HONEST_SCHEDULE_DISCLAIMER =
  'Emails are sent through your verified Gmail account by the background worker when the scheduled time arrives. "Accepted by Gmail" indicates Gmail API accepted the message for dispatch — inbox delivery, opens, and reads cannot be verified.';

export const DST_HELP_COPY =
  'Times are validated on the server using IANA timezone rules and stored in UTC. Nonexistent spring-forward DST times are rejected, and ambiguous fall-back times require picking the earlier or later occurrence.';

export function detectBrowserTimezone() {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (tz && typeof tz === 'string') return tz;
  } catch {
    // ignore in restricted environments
  }
  return 'UTC';
}

export function getDefaultFutureDateTime(offsetMinutes = 60) {
  const future = new Date(Date.now() + offsetMinutes * 60 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return {
    localDate: `${future.getFullYear()}-${pad(future.getMonth() + 1)}-${pad(future.getDate())}`,
    localTime: `${pad(future.getHours())}:${pad(future.getMinutes())}`,
  };
}

export function extractApiError(err, fallback = 'Request failed. Please try again.') {
  const data = err?.response?.data;
  return {
    message: data?.message || err?.message || fallback,
    code: data?.code || data?.error_code || '',
    errors: data?.errors || {},
    details: data?.errors?.details || null,
  };
}
