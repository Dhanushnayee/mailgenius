/**
 * Phase 16 Real Gmail Sending, Outgoing Attachments & Delivery Management constants.
 *
 * Delivery terminology contract:
 * - Gmail API returning HTTP 200 confirms ONLY that Gmail accepted the submission.
 * - Never display false "Delivered", "Opened", or "Read by recipient" statuses.
 */

export const GMAIL_SEND_SCOPE = 'https://www.googleapis.com/auth/gmail.send';

export const HONEST_DELIVERY_NOTE =
  'Status reflects Gmail API submission acceptance only — Gmail does not guarantee recipient inbox placement, open, or read tracking.';

export const SEND_ACCEPTED_MESSAGE = 'Email accepted by Gmail successfully.';

export const SEND_STATUS_META = {
  draft: {
    label: 'Draft',
    variant: 'neutral',
    description: 'Saved locally in MailGenius AI. Not submitted to Gmail.',
  },
  queued: {
    label: 'Queued',
    variant: 'info',
    description: 'Queued for submission to Gmail.',
  },
  sending: {
    label: 'Sending',
    variant: 'info',
    description: 'Submitting encoded message to Gmail API.',
  },
  sent: {
    label: 'Accepted by Gmail',
    variant: 'success',
    description: 'Gmail API accepted this email for processing.',
  },
  failed: {
    label: 'Send Failed',
    variant: 'error',
    description: 'Gmail did not accept this attempt. Your draft has been preserved.',
  },
  unknown: {
    label: 'Outcome Uncertain',
    variant: 'warning',
    description:
      'The connection timed out or dropped before confirmation. Check status or your Gmail Sent folder before sending again.',
  },
  pending_confirmation: {
    label: 'Pending Confirmation',
    variant: 'warning',
    description: 'Waiting to confirm whether Gmail accepted this message.',
  },
  cancelled: {
    label: 'Cancelled',
    variant: 'neutral',
    description: 'Cancelled before submission.',
  },
};

export const GMAIL_SEND_DEFAULT_LIMITS = {
  max_file_size_mb: 10,
  max_file_size_bytes: 10 * 1024 * 1024,
  max_attachments: 10,
  max_raw_message_bytes: 25 * 1024 * 1024,
  max_raw_message_mb: 25,
  max_recipients_total: 100,
  max_recipients_per_field: 50,
};

export const GMAIL_SEND_ERROR_MESSAGES = {
  gmail_connection_required:
    'Connect a Google account before sending emails via Gmail. Your draft is safely preserved.',
  gmail_send_scope_required:
    'Gmail sending permission is required to send emails from your connected account. Your draft will be preserved while you authorize.',
  gmail_reauthorization_required:
    'Your Google authorization expired or was revoked. Reauthorize your Google account before sending.',
  gmail_quota_exceeded:
    'Your Gmail daily sending quota has been reached. Your draft is saved; try again later.',
  gmail_rate_limited:
    'Gmail rate limit reached. Your draft is saved; please wait a moment before trying again.',
  gmail_message_too_large:
    'Total encoded message size exceeds Gmail’s 25 MB limit after attachment MIME/base64 encoding. Remove or compress attachments and try again.',
  gmail_send_outcome_uncertain:
    'The connection to Gmail timed out before confirmation. MailGenius AI did not retry automatically to prevent duplicate emails.',
  draft_changed_during_send:
    'This draft changed after you opened the send preview. Review the latest changes and confirm sending again.',
  sender_mismatch:
    'Emails must be sent from your verified connected Gmail account address.',
  gmail_send_disabled:
    'Gmail sending is currently disabled by server configuration.',
  default: 'Unable to send email through Gmail right now. Your draft has been preserved.',
};

const SAFE_GMAIL_MESSAGE_ID_RE = /^[A-Za-z0-9_-]{4,128}$/;

/**
 * Construct a validated Gmail web URL for an accepted message ID, or null if invalid.
 */
export function buildSafeGmailSentUrl(providerMessageId) {
  if (!providerMessageId || typeof providerMessageId !== 'string') return null;
  const cleaned = providerMessageId.trim();
  if (!SAFE_GMAIL_MESSAGE_ID_RE.test(cleaned)) return null;
  return `https://mail.google.com/mail/u/0/#sent/${cleaned}`;
}

/**
 * Generate a unique client-side idempotency key for a single confirmed send attempt.
 */
export function generateSendIdempotencyKey(draftId = null) {
  const prefix = draftId ? `mg-${String(draftId).slice(0, 8)}` : 'mg-send';
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  const rand = Math.random().toString(36).slice(2, 12);
  return `${prefix}-${Date.now().toString(36)}-${rand}`;
}

/**
 * Estimate total RFC 5322 MIME size accounting for base64 (4/3) attachment expansion.
 */
export function estimateOutgoingMimeBytes({
  bodyText = '',
  bodyHtml = '',
  attachments = [],
} = {}) {
  const textBytes = new TextEncoder().encode(bodyText || '').length;
  const htmlBytes = new TextEncoder().encode(bodyHtml || '').length;
  const rawAttachmentsBytes = (attachments || []).reduce(
    (sum, att) => sum + Math.max(0, Number(att?.file_size || att?.size || 0)),
    0,
  );
  const encodedAttachmentsBytes = (attachments || []).reduce((sum, att) => {
    const raw = Math.max(0, Number(att?.file_size || att?.size || 0));
    return sum + Math.ceil(raw / 3) * 4 * 1.03 + 320;
  }, 0);
  const framingOverhead = 1024 + (htmlBytes > 0 ? 512 : 0);
  const estimatedMimeBytes = Math.round(
    framingOverhead + textBytes + htmlBytes + encodedAttachmentsBytes,
  );
  return {
    rawAttachmentsBytes,
    estimatedMimeBytes,
  };
}

/**
 * Mirror backend cross-field duplicate recipient precedence (`To > CC > BCC`)
 * so users receive transparent guidance before and during send confirmation.
 */
export function resolveCrossFieldDuplicateRecipients(
  toRecipients = [],
  ccRecipients = [],
  bccRecipients = [],
) {
  const seen = new Map();
  const resolved = { to: [], cc: [], bcc: [] };
  const notices = [];

  const groups = [
    ['to', 'To', toRecipients],
    ['cc', 'CC', ccRecipients],
    ['bcc', 'BCC', bccRecipients],
  ];

  groups.forEach(([key, label, list]) => {
    (Array.isArray(list) ? list : []).forEach((raw) => {
      const normalized = String(raw || '').trim().toLowerCase();
      if (!normalized) return;
      if (seen.has(normalized)) {
        const keptIn = seen.get(normalized);
        if (keptIn !== key) {
          notices.push({
            email: normalized,
            kept_in: keptIn,
            removed_from: key,
            message: `${normalized} appears in both ${keptIn.toUpperCase()} and ${label}. Kept in ${keptIn.toUpperCase()} to prevent duplicate delivery.`,
          });
        }
        return;
      }
      seen.set(normalized, key);
      resolved[key].push(normalized);
    });
  });

  return {
    to_recipients: resolved.to,
    cc_recipients: resolved.cc,
    bcc_recipients: resolved.bcc,
    recipient_count: resolved.to.length + resolved.cc.length + resolved.bcc.length,
    duplicate_notices: notices,
  };
}

export function resolveGmailSendErrorMessage(errorCode, fallbackMessage = '') {
  if (errorCode && GMAIL_SEND_ERROR_MESSAGES[errorCode]) {
    return GMAIL_SEND_ERROR_MESSAGES[errorCode];
  }
  if (fallbackMessage && typeof fallbackMessage === 'string') {
    return fallbackMessage;
  }
  return GMAIL_SEND_ERROR_MESSAGES.default;
}

export function formatMimeBytes(bytes) {
  const value = Math.max(0, Number(bytes || 0));
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(2)} MB`;
}
