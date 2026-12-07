/**
 * Phase 15 Read-Only Gmail Inbox, Threads, Drafts & Synchronization UI constants.
 * Strictly read-only: no send, reply, forward, label modification, or draft write actions.
 */

export const GMAIL_READONLY_SCOPE = 'https://www.googleapis.com/auth/gmail.readonly';

export const GMAIL_SYSTEM_FOLDERS = [
  { id: 'INBOX', label: 'Inbox', group: 'primary', route: '/app/inbox' },
  { id: 'STARRED', label: 'Starred', group: 'primary', route: '/app/inbox/labels/STARRED' },
  { id: 'IMPORTANT', label: 'Important', group: 'primary', route: '/app/inbox/labels/IMPORTANT' },
  { id: 'SENT', label: 'Sent', group: 'primary', route: '/app/inbox/labels/SENT', readOnlyNote: true },
  { id: 'DRAFT', label: 'Drafts', group: 'primary', route: '/app/inbox/drafts', isDraftsRoute: true },
  { id: 'ALL_MAIL', label: 'All Mail', group: 'secondary', route: '/app/inbox/labels/ALL_MAIL' },
  { id: 'SPAM', label: 'Spam', group: 'secondary', route: '/app/inbox/labels/SPAM' },
  { id: 'TRASH', label: 'Trash', group: 'secondary', route: '/app/inbox/labels/TRASH' },
];

export const GMAIL_CATEGORY_LABELS = [
  { id: 'CATEGORY_PERSONAL', label: 'Primary' },
  { id: 'CATEGORY_SOCIAL', label: 'Social' },
  { id: 'CATEGORY_PROMOTIONS', label: 'Promotions' },
  { id: 'CATEGORY_UPDATES', label: 'Updates' },
  { id: 'CATEGORY_FORUMS', label: 'Forums' },
];

export const GMAIL_SYNC_UI_STATES = {
  not_connected: {
    label: 'Not Connected',
    variant: 'neutral',
    description: 'Connect your Google account before enabling Gmail inbox access.',
  },
  permission_required: {
    label: 'Permission Required',
    variant: 'warning',
    description: 'Grant read-only Gmail permission to synchronize your messages and drafts.',
  },
  not_synchronized: {
    label: 'Not Synchronized',
    variant: 'info',
    description: 'Choose your synchronization scope and start initial Gmail synchronization.',
  },
  syncing: {
    label: 'Synchronizing',
    variant: 'info',
    description: 'Synchronizing messages, threads, labels, and drafts from Gmail.',
  },
  completed: {
    label: 'Synchronized',
    variant: 'success',
    description: 'Your Gmail inbox is synchronized in read-only mode.',
  },
  paused: {
    label: 'Sync Paused',
    variant: 'warning',
    description: 'Automatic Gmail synchronization is currently paused.',
  },
  failed: {
    label: 'Sync Failed',
    variant: 'error',
    description: 'The last synchronization attempt failed. Review details or refresh to retry.',
  },
  reauthorization_required: {
    label: 'Reauthorization Required',
    variant: 'error',
    description: 'Your Gmail authorization expired or was revoked. Reauthorize to resume.',
  },
};

export const GMAIL_SYNC_SCOPE_PRESETS = [
  {
    value: 'inbox_only',
    label: 'Inbox Only (Recommended)',
    description: 'Synchronizes recent messages in your Inbox label.',
  },
  {
    value: 'inbox_and_starred',
    label: 'Inbox & Starred',
    description: 'Synchronizes recent Inbox messages plus starred emails across your mailbox.',
  },
  {
    value: 'selected_labels',
    label: 'Selected Labels',
    description: 'Choose specific Gmail system or user labels to synchronize.',
  },
];

export const GMAIL_SYNC_WINDOW_OPTIONS = [
  { value: 7, label: 'Last 7 days' },
  { value: 14, label: 'Last 14 days' },
  { value: 30, label: 'Last 30 days (Default)' },
  { value: 90, label: 'Last 90 days' },
  { value: 180, label: 'Last 180 days' },
];

export const GMAIL_SYNC_MAX_MESSAGES_OPTIONS = [
  { value: 50, label: 'Up to 50 messages' },
  { value: 100, label: 'Up to 100 messages (Default)' },
  { value: 250, label: 'Up to 250 messages' },
  { value: 500, label: 'Up to 500 messages' },
];

export const GMAIL_SORT_OPTIONS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'sender', label: 'Sender (A–Z)' },
  { value: 'subject', label: 'Subject (A–Z)' },
];

export const GMAIL_DRAFT_STATUS_META = {
  synced: { label: 'Synced from Gmail', variant: 'info' },
  updated: { label: 'Updated in Gmail', variant: 'success' },
  deleted_on_provider: { label: 'Deleted in Gmail', variant: 'warning' },
};

export function formatGmailTimestamp(isoString, { compact = false } = {}) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  const now = new Date();
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();

  if (compact) {
    if (sameDay) {
      return date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
    }
    if (date.getFullYear() === now.getFullYear()) {
      return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    }
    return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
  }

  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatFileSize(bytes = 0) {
  const num = Number(bytes || 0);
  if (!Number.isFinite(num) || num <= 0) return '0 B';
  if (num < 1024) return `${num} B`;
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`;
  return `${(num / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatRecipientList(recipients = []) {
  if (!Array.isArray(recipients) || recipients.length === 0) return '—';
  return recipients
    .map((item) => {
      if (!item) return '';
      if (item.name && item.email) return `${item.name} <${item.email}>`;
      return item.email || item.name || '';
    })
    .filter(Boolean)
    .join(', ');
}
