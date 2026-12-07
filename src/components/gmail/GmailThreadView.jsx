import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ChevronLeft, ChevronRight, Lock, Users } from 'lucide-react';
import { Badge, Button, Skeleton } from '@/components/ui';
import GmailErrorState from './GmailErrorState';
import GmailThreadMessage from './GmailThreadMessage';

/**
 * Chronological read-only Gmail conversation thread view with expand/collapse controls
 * and pagination for long threads. Latest message expands by default.
 */
export default function GmailThreadView({
  thread,
  loading = false,
  error = null,
  onRetry = null,
  onPageChange = null,
}) {
  const [expandedIds, setExpandedIds] = useState({});

  const messages = Array.isArray(thread?.messages) ? thread.messages : [];
  const latestMessageKey =
    messages.length > 0
      ? messages[messages.length - 1]?.id || messages[messages.length - 1]?.gmail_message_id || ''
      : '';

  useEffect(() => {
    setExpandedIds(latestMessageKey ? { [latestMessageKey]: true } : {});
  }, [thread?.id, latestMessageKey]);

  if (loading && !thread) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-7 w-1/2" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <GmailErrorState
        title="Unable to load conversation thread"
        error={error}
        onRetry={onRetry}
      />
    );
  }

  if (!thread) return null;

  const participants = Array.isArray(thread.participants) ? thread.participants : [];
  const pagination = thread.messages_pagination || {};

  const toggleMessage = (key) => {
    setExpandedIds((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const expandAll = () => {
    const next = {};
    messages.forEach((m) => {
      next[m.id || m.gmail_message_id] = true;
    });
    setExpandedIds(next);
  };

  const collapseAll = () => {
    setExpandedIds({});
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/app/inbox"
              className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Back to Inbox</span>
            </Link>
            <Badge variant="neutral" icon={<Lock className="h-3 w-3" />}>
              Read-Only Conversation
            </Badge>
            <Badge variant="info">
              {thread.message_count} {thread.message_count === 1 ? 'message' : 'messages'}
            </Badge>
          </div>

          <h1 className="text-lg font-semibold text-[var(--color-text-primary)]">
            {thread.subject || '(No subject)'}
          </h1>

          {participants.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-[var(--color-text-secondary)]">
              <Users className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
              <span>
                {participants
                  .map((p) => p.name || p.email)
                  .filter(Boolean)
                  .join(', ')}
              </span>
            </div>
          )}
        </div>

        {messages.length > 1 && (
          <div className="flex items-center gap-1.5">
            <Button type="button" size="sm" variant="outline" onClick={expandAll}>
              Expand All
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={collapseAll}>
              Collapse All
            </Button>
          </div>
        )}
      </div>

      <div className="space-y-3">
        {messages.map((msg) => {
          const key = msg.id || msg.gmail_message_id;
          return (
            <GmailThreadMessage
              key={key}
              message={msg}
              expanded={Boolean(expandedIds[key])}
              onToggle={() => toggleMessage(key)}
            />
          );
        })}
      </div>

      {pagination.total_pages > 1 && (
        <div className="flex items-center justify-between rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5 text-xs text-[var(--color-text-muted)]">
          <span className="tabular-nums">
            Thread page {pagination.page} of {pagination.total_pages} ({pagination.total_items}{' '}
            messages)
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!pagination.has_previous || loading}
              onClick={() => onPageChange?.(pagination.page - 1)}
              leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
            >
              Previous
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!pagination.has_next || loading}
              onClick={() => onPageChange?.(pagination.page + 1)}
              rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
