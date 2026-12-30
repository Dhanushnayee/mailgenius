const EMAIL_PATTERN = /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$/;

export const MAX_SUBJECT_LENGTH = 255;
export const MAX_RECIPIENTS_PER_FIELD = 50;

export const ALLOWED_ATTACHMENT_EXTENSIONS = new Set([
  'pdf',
  'doc',
  'docx',
  'txt',
  'rtf',
  'csv',
  'xls',
  'xlsx',
  'ppt',
  'pptx',
  'png',
  'jpg',
  'jpeg',
  'gif',
  'webp',
  'zip',
]);

export const BLOCKED_EXECUTABLE_EXTENSIONS = new Set([
  'exe',
  'bat',
  'cmd',
  'com',
  'msi',
  'sh',
  'bash',
  'zsh',
  'ps1',
  'vbs',
  'js',
  'mjs',
  'cjs',
  'jsx',
  'ts',
  'jar',
  'app',
  'dmg',
  'pkg',
  'deb',
  'rpm',
  'dll',
  'so',
  'dylib',
  'scr',
  'pif',
  'hta',
  'html',
  'htm',
  'svg',
  'php',
  'py',
  'rb',
  'pl',
]);

export const DEFAULT_ATTACHMENT_LIMITS = {
  maxFileSizeBytes: 10 * 1024 * 1024, // 10 MB per file
  maxTotalSizeBytes: 25 * 1024 * 1024, // 25 MB per draft
  maxAttachments: 10,
};

export function normalizeEmailAddress(value) {
  return String(value ?? '').trim().toLowerCase();
}

export function isValidEmailAddress(value) {
  const normalized = normalizeEmailAddress(value);
  if (!normalized || normalized.length > 254) {
    return false;
  }
  if (normalized.includes('\r') || normalized.includes('\n')) {
    return false;
  }
  return EMAIL_PATTERN.test(normalized);
}

/**
 * Split user-entered or pasted text into individual candidate email tokens.
 * Supports comma, semicolon, whitespace, or newline separated input.
 */
export function parseRecipientTokens(rawText) {
  if (!rawText) {
    return [];
  }
  return String(rawText)
    .split(/[,;\n\r]+/)
    .map((part) => {
      const trimmed = part.trim();
      // Support "Display Name <user@example.com>" paste format gracefully
      const angleMatch = trimmed.match(/<([^<>]+)>/);
      return normalizeEmailAddress(angleMatch ? angleMatch[1] : trimmed);
    })
    .filter(Boolean);
}

/**
 * Validate and merge one or more candidate emails into an existing list without duplicates.
 */
export function mergeUniqueRecipients(
  existingList = [],
  rawInput = '',
  maxCount = MAX_RECIPIENTS_PER_FIELD,
) {
  const existingNormalized = new Set(existingList.map(normalizeEmailAddress));
  const tokens = Array.isArray(rawInput)
    ? rawInput.map(normalizeEmailAddress).filter(Boolean)
    : parseRecipientTokens(rawInput);

  const nextList = [...existingList];
  const added = [];
  const duplicates = [];
  const invalid = [];
  let limitExceeded = false;

  for (const token of tokens) {
    if (!isValidEmailAddress(token)) {
      invalid.push(token);
      continue;
    }
    if (existingNormalized.has(token)) {
      duplicates.push(token);
      continue;
    }
    if (nextList.length >= maxCount) {
      limitExceeded = true;
      continue;
    }
    existingNormalized.add(token);
    nextList.push(token);
    added.push(token);
  }

  return {
    nextList,
    added,
    duplicates,
    invalid,
    limitExceeded,
  };
}

/**
 * Validate an outbound hyperlink URL for the rich-text editor.
 * Allows only https://, http://, and mailto: URLs.
 */
export function validateHyperlinkUrl(rawUrl) {
  const trimmed = String(rawUrl ?? '').trim();
  if (!trimmed) {
    return { valid: false, url: '', error: 'Please enter a URL.' };
  }

  // If user typed a bare domain like example.com, default to https://
  const candidate =
    /^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(trimmed) || trimmed.startsWith('mailto:')
      ? trimmed
      : `https://${trimmed}`;

  try {
    const parsed = new URL(candidate);
    if (!['https:', 'http:', 'mailto:'].includes(parsed.protocol)) {
      return {
        valid: false,
        url: '',
        error: 'Only https://, http://, and mailto: links are allowed.',
      };
    }
    if (
      (parsed.protocol === 'https:' || parsed.protocol === 'http:') &&
      !parsed.hostname.includes('.') &&
      parsed.hostname !== 'localhost'
    ) {
      return {
        valid: false,
        url: '',
        error: 'Please enter a valid web address (for example, https://example.com).',
      };
    }
    return { valid: true, url: parsed.toString(), error: '' };
  } catch {
    return {
      valid: false,
      url: '',
      error: 'Please enter a valid URL starting with https://, http://, or mailto:.',
    };
  }
}

export function getFileExtension(filename = '') {
  const cleaned = String(filename).trim();
  const dotIndex = cleaned.lastIndexOf('.');
  if (dotIndex <= 0 || dotIndex === cleaned.length - 1) {
    return '';
  }
  return cleaned.slice(dotIndex + 1).toLowerCase();
}

export function formatFileSize(bytes) {
  const numeric = Number(bytes);
  if (!Number.isFinite(numeric) || numeric < 0) {
    return '0 B';
  }
  if (numeric < 1024) {
    return `${numeric} B`;
  }
  if (numeric < 1024 * 1024) {
    return `${(numeric / 1024).toFixed(1)} KB`;
  }
  return `${(numeric / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateAttachmentFile(
  file,
  existingAttachments = [],
  limits = DEFAULT_ATTACHMENT_LIMITS,
) {
  if (!file) {
    return { valid: false, error: 'No file selected.' };
  }

  const name = file.name || '';
  const ext = getFileExtension(name);

  if (!ext || BLOCKED_EXECUTABLE_EXTENSIONS.has(ext)) {
    return {
      valid: false,
      error: `"${name}" cannot be attached because executable or script files are blocked for security.`,
    };
  }

  if (!ALLOWED_ATTACHMENT_EXTENSIONS.has(ext)) {
    return {
      valid: false,
      error: `".${ext}" files are not supported. Allowed types: PDF, Office documents, TXT, CSV, images, and ZIP.`,
    };
  }

  if (file.size <= 0) {
    return {
      valid: false,
      error: `"${name}" is empty (0 bytes) and cannot be attached.`,
    };
  }

  if (file.size > limits.maxFileSizeBytes) {
    return {
      valid: false,
      error: `"${name}" exceeds the maximum file size of ${formatFileSize(limits.maxFileSizeBytes)}.`,
    };
  }

  if (existingAttachments.length >= limits.maxAttachments) {
    return {
      valid: false,
      error: `A draft can include at most ${limits.maxAttachments} attachments.`,
    };
  }

  const currentTotal = existingAttachments.reduce(
    (sum, item) => sum + (Number(item?.file_size) || 0),
    0,
  );
  if (currentTotal + file.size > limits.maxTotalSizeBytes) {
    return {
      valid: false,
      error: `Adding "${name}" would exceed the ${formatFileSize(limits.maxTotalSizeBytes)} total attachment limit for this draft.`,
    };
  }

  return { valid: true, error: '' };
}

/**
 * Validate draft metadata before manual save or status change.
 * Local in-progress drafts can be saved without recipients or subject; marking as "ready"
 * requires at least one To recipient and a non-empty subject.
 */
export function validateDraftFields({
  fromEmail = '',
  toRecipients = [],
  ccRecipients = [],
  bccRecipients = [],
  subject = '',
  status = 'draft',
}) {
  const errors = {};

  if (fromEmail && !isValidEmailAddress(fromEmail)) {
    errors.from_email = 'From address must be a valid email address.';
  }

  const invalidTo = toRecipients.filter((item) => !isValidEmailAddress(item));
  if (invalidTo.length > 0) {
    errors.to_recipients = `Invalid recipient email: ${invalidTo[0]}`;
  }

  const invalidCc = ccRecipients.filter((item) => !isValidEmailAddress(item));
  if (invalidCc.length > 0) {
    errors.cc_recipients = `Invalid CC email: ${invalidCc[0]}`;
  }

  const invalidBcc = bccRecipients.filter((item) => !isValidEmailAddress(item));
  if (invalidBcc.length > 0) {
    errors.bcc_recipients = `Invalid BCC email: ${invalidBcc[0]}`;
  }

  if (String(subject || '').length > MAX_SUBJECT_LENGTH) {
    errors.subject = `Subject cannot exceed ${MAX_SUBJECT_LENGTH} characters.`;
  }

  if (status === 'ready') {
    if (toRecipients.length === 0) {
      errors.to_recipients = 'Add at least one recipient before marking this draft as Ready.';
    }
    if (!String(subject || '').trim()) {
      errors.subject = 'Add a subject line before marking this draft as Ready.';
    }
  }

  return errors;
}

export function formatDraftTimestamp(isoString) {
  if (!isoString) {
    return '';
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return '';
  }

  const diffMs = Date.now() - parsed.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) {
    return 'Just now';
  }
  if (diffMin < 60) {
    return `${diffMin}m ago`;
  }
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 24) {
    return `${diffHours}h ago`;
  }
  return parsed.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: parsed.getFullYear() === new Date().getFullYear() ? undefined : 'numeric',
  });
}

export function formatExactDateTime(isoString) {
  if (!isoString) {
    return '—';
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }
  return parsed.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}
