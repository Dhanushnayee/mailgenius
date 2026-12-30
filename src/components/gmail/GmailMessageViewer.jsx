import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import DOMPurify from 'dompurify';
import {
  ArrowLeft,
  Bookmark,
  ExternalLink,
  ImageOff,
  Lock,
  MessageSquare,
  Paperclip,
  Star,
} from 'lucide-react';
import { Badge, Button, Skeleton } from '@/components/ui';
import {
  formatFileSize,
  formatGmailTimestamp,
  formatRecipientList,
} from '@/constants/gmailInbox';
import GmailErrorState from './GmailErrorState';

const GMAIL_SAFE_HTML_TAGS = [
  'p',
  'br',
  'div',
  'span',
  'strong',
  'b',
  'em',
  'i',
  'u',
  's',
  'del',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'ul',
  'ol',
  'li',
  'blockquote',
  'pre',
  'code',
  'hr',
  'a',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
];

const SAFE_LINK_SCHEMES = new Set(['http:', 'https:', 'mailto:']);

let gmailHookRegistered = false;

function sanitizeGmailHtmlForDisplay(rawHtml = '') {
  if (!rawHtml || typeof rawHtml !== 'string') return '';
  if (!gmailHookRegistered && typeof DOMPurify?.addHook === 'function') {
    DOMPurify.addHook('afterSanitizeAttributes', (node) => {
      if (node.tagName === 'A') {
        const href = node.getAttribute('href') || '';
        try {
          const parsed = new URL(href, 'https://mailgenius.invalid');
          if (!SAFE_LINK_SCHEMES.has(parsed.protocol)) {
            node.removeAttribute('href');
          } else {
            node.setAttribute('target', '_blank');
            node.setAttribute('rel', 'noopener noreferrer');
          }
        } catch {
          node.removeAttribute('href');
        }
      }
    });
    gmailHookRegistered = true;
  }

  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: GMAIL_SAFE_HTML_TAGS,
    ALLOWED_ATTR: ['href', 'target', 'rel', 'title', 'colspan', 'rowspan'],
    ALLOW_DATA_ATTR: false,
    FORBID_TAGS: [
      'script',
      'style',
      'iframe',
      'object',
      'embed',
      'form',
      'input',
      'button',
      'textarea',
      'select',
      'svg',
      'math',
      'img',
      'picture',
      'source',
      'video',
      'audio',
      'link',
      'meta',
    ],
    FORBID_ATTR: ['style', 'onerror', 'onload', 'onclick', 'onmouseover', 'onfocus', 'src', 'srcset'],
  });
}

/**
 * Strictly read-only Gmail message viewer with server+client HTML sanitization,
 * blocked remote image disclosure, HTML/Plain-text toggle, attachment metadata list,
 * and navigation to full conversation thread view.
 * Intentionally provides NO send, reply, forward, delete, or label-modify controls.
 */
export default function GmailMessageViewer({
  message,
  loading = false,
  error = null,
  onRetry = null,
  showBackLink = false,
  compactHeader = false,
}) {
  const [viewMode, setViewMode] = useState('html');

  const safeHtml = useMemo(
    () => sanitizeGmailHtmlForDisplay(message?.body_html || ''),
    [message?.body_html],
  );

  if (loading) {
    return (
      <div className="space-y-4 p-5" aria-busy="true">
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-5">
        <GmailErrorState
          title="Unable to load Gmail message"
          error={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (!message) {
    return (
      <div className="flex h-full min-h-[260px] flex-col items-center justify-center p-6 text-center text-[var(--color-text-muted)]">
        <p className="text-sm font-medium text-[var(--color-text-secondary)]">
          Select a Gmail message to read
        </p>
        <p className="mt-1 max-w-xs text-xs">
          Synchronized messages are displayed safely in read-only mode with remote tracking images blocked.
        </p>
      </div>
    );
  }

  const hasHtml = Boolean(safeHtml.trim());
  const hasPlain = Boolean((message.body_text || '').trim());
  const effectiveMode = viewMode === 'html' && hasHtml ? 'html' : hasPlain ? 'text' : 'html';
  const attachments = Array.isArray(message.attachment_metadata)
    ? message.attachment_metadata
    : [];
  const blockedImages = Number(message.blocked_remote_images_count || 0);
  const labels = Array.isArray(message.labels) ? message.labels : [];
  const threadRouteId = message.thread_uuid || message.gmail_thread_id;

  return (
    <article className="flex h-full min-h-0 flex-col bg-[var(--color-surface)]">
      {/* Header */}
      <header className="border-b border-[var(--color-border)] px-5 py-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            {showBackLink && (
              <Link
                to="/app/inbox"
                className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Back to Inbox</span>
              </Link>
            )}
            <Badge variant="neutral" icon={<Lock className="h-3 w-3" />}>
              Read-Only
            </Badge>
            {message.is_starred && (
              <Badge variant="warning" icon={<Star className="h-3 w-3" />}>
                Starred
              </Badge>
            )}
            {message.is_important && (
              <Badge variant="info" icon={<Bookmark className="h-3 w-3" />}>
                Important
              </Badge>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {threadRouteId && (
              <Link
                to={`/app/inbox/threads/${encodeURIComponent(threadRouteId)}`}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
              >
                <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  View Thread
                  {Number(message.thread_message_count || 1) > 1
                    ? ` (${message.thread_message_count})`
                    : ''}
                </span>
              </Link>
            )}

            {!compactHeader && message.id && !showBackLink && (
              <Link
                to={`/app/inbox/${encodeURIComponent(message.id)}`}
                className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
              >
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Full View</span>
              </Link>
            )}
          </div>
        </div>

        <h1 className="text-base font-semibold leading-snug text-[var(--color-text-primary)] sm:text-lg">
          {message.subject || '(No subject)'}
        </h1>

        <dl className="grid gap-1 text-xs text-[var(--color-text-secondary)]">
          <div className="flex flex-wrap gap-1.5">
            <dt className="font-semibold text-[var(--color-text-primary)]">From:</dt>
            <dd className="break-all">
              {message.sender_name && message.sender_email
                ? `${message.sender_name} <${message.sender_email}>`
                : message.sender_email || message.sender_name || '(Unknown sender)'}
            </dd>
          </div>
          {Array.isArray(message.recipient_metadata) && message.recipient_metadata.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              <dt className="font-semibold text-[var(--color-text-primary)]">To:</dt>
              <dd className="break-all">{formatRecipientList(message.recipient_metadata)}</dd>
            </div>
          )}
          {Array.isArray(message.cc_metadata) && message.cc_metadata.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              <dt className="font-semibold text-[var(--color-text-primary)]">Cc:</dt>
              <dd className="break-all">{formatRecipientList(message.cc_metadata)}</dd>
            </div>
          )}
          <div className="flex flex-wrap gap-1.5">
            <dt className="font-semibold text-[var(--color-text-primary)]">Date:</dt>
            <dd>{formatGmailTimestamp(message.received_at || message.sent_at)}</dd>
          </div>
        </dl>

        {labels.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
            {labels.map((lbl) => (
              <Badge key={lbl.gmail_label_id} variant="neutral">
                {lbl.name}
              </Badge>
            ))}
          </div>
        )}
      </header>

      {/* Body area */}
      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4 space-y-4">
        {blockedImages > 0 && (
          <div
            role="note"
            className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3 py-2 text-xs text-[var(--color-warning-text)]"
          >
            <ImageOff className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              {blockedImages} remote {blockedImages === 1 ? 'image was' : 'images were'} blocked
              for your privacy and tracking protection.
            </span>
          </div>
        )}

        {hasHtml && hasPlain && (
          <div className="flex items-center gap-1.5">
            <Button
              type="button"
              size="sm"
              variant={effectiveMode === 'html' ? 'primary' : 'outline'}
              onClick={() => setViewMode('html')}
            >
              Formatted HTML
            </Button>
            <Button
              type="button"
              size="sm"
              variant={effectiveMode === 'text' ? 'primary' : 'outline'}
              onClick={() => setViewMode('text')}
            >
              Plain Text
            </Button>
          </div>
        )}

        {effectiveMode === 'html' && hasHtml ? (
          <div
            data-testid="gmail-sanitized-html-body"
            className="prose prose-sm max-w-none break-words text-[var(--color-text-primary)] [&_a]:text-[var(--color-primary)] [&_a]:underline [&_blockquote]:border-l-2 [&_blockquote]:border-[var(--color-border)] [&_blockquote]:pl-3 [&_blockquote]:text-[var(--color-text-secondary)]"
            dangerouslySetInnerHTML={{ __html: safeHtml }}
          />
        ) : hasPlain ? (
          <pre
            data-testid="gmail-plain-text-body"
            className="whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-[var(--color-text-primary)]"
          >
            {message.body_text}
          </pre>
        ) : (
          <p className="text-sm italic text-[var(--color-text-muted)]">
            {message.snippet || 'No readable body content available for this message.'}
          </p>
        )}

        {attachments.length > 0 && (
          <section
            aria-label="Attachment metadata"
            className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 space-y-2"
          >
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--color-text-primary)]">
              <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Attachments ({attachments.length} metadata entries)</span>
            </div>
            <ul className="divide-y divide-[var(--color-border)] text-xs">
              {attachments.map((att, idx) => (
                <li
                  key={`${att.filename}-${idx}`}
                  className="flex flex-wrap items-center justify-between gap-2 py-1.5"
                >
                  <span className="font-medium text-[var(--color-text-primary)]">
                    {att.filename || 'attachment'}
                  </span>
                  <span className="font-code text-[11px] text-[var(--color-text-muted)]">
                    {att.mime_type || 'application/octet-stream'} · {formatFileSize(att.size_bytes)}
                  </span>
                </li>
              ))}
            </ul>
            <p className="text-[11px] text-[var(--color-text-muted)]">
              Attachment metadata is displayed in read-only mode; binary attachment downloads are not enabled in Phase 15.
            </p>
          </section>
        )}
      </div>
    </article>
  );
}
