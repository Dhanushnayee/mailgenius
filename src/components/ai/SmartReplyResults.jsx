import { useState } from 'react';
import {
  AlertTriangle,
  Check,
  Copy,
  Edit3,
  FileEdit,
  RefreshCw,
  Shuffle,
} from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import AIResultActions from '@/components/ai/AIResultActions';
import { useToast } from '@/hooks/useToast';

function plainTextToSimpleHtml(text) {
  const escaped = String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  return escaped
    .split(/\n\s*\n/)
    .filter((block) => block.trim())
    .map((block) => `<p>${block.trim().replace(/\n/g, '<br>')}</p>`)
    .join('');
}

/**
 * Renders 1–3 generated Smart Reply options with copy, inline edit-before-insertion,
 * regenerate, generate alternative, and Compose insertion controls.
 */
export default function SmartReplyResults({
  result,
  mode = 'standalone',
  staleWarning = false,
  onRegenerate,
  onGenerateAlternative,
  onInsertReply,
  onReplaceReply,
  loading = false,
}) {
  const { showToast } = useToast();
  const [copiedIdx, setCopiedIdx] = useState(null);
  const [editingIdx, setEditingIdx] = useState(null);
  const [editedBodies, setEditedBodies] = useState({});

  if (!result || !Array.isArray(result.replies) || result.replies.length === 0) {
    return null;
  }

  const getEffectiveReply = (reply) => {
    const customText = editedBodies[reply.index];
    if (typeof customText === 'string') {
      return {
        ...reply,
        body_text: customText,
        body_html: plainTextToSimpleHtml(customText),
      };
    }
    return reply;
  };

  const handleCopy = async (reply) => {
    const effective = getEffectiveReply(reply);
    try {
      await navigator.clipboard.writeText(effective.body_text);
      setCopiedIdx(reply.index);
      showToast({
        title: 'Reply copied',
        description: 'Smart reply copied to your clipboard.',
        variant: 'success',
        duration: 2000,
      });
      setTimeout(() => setCopiedIdx((prev) => (prev === reply.index ? null : prev)), 2000);
    } catch {
      showToast({
        title: 'Copy failed',
        description: 'Please copy the reply text manually.',
        variant: 'error',
      });
    }
  };

  return (
    <div
      data-testid="smart-reply-results"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
            Generated Smart Replies ({result.replies.length})
          </h3>
          <p className="text-xs text-[var(--color-text-muted)]">
            Review, edit if desired, or insert your preferred response into Compose Email.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={loading}
            onClick={onGenerateAlternative}
            leftIcon={<Shuffle className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Generate alternative
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={loading}
            onClick={onRegenerate}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Regenerate
          </Button>
        </div>
      </div>

      {staleWarning && (
        <div
          role="alert"
          data-testid="smart-reply-stale-warning"
          className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3.5 py-2.5 text-xs text-[var(--color-warning-text)]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Your Compose draft changed while these replies were open. Replace is disabled to avoid
            overwriting newer edits — you can still copy or insert at cursor.
          </span>
        </div>
      )}

      {Array.isArray(result.missing_information) && result.missing_information.length > 0 && (
        <div className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3.5">
          <p className="text-xs font-semibold text-[var(--color-warning-text)]">
            Missing details noted (not fabricated by AI):
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[var(--color-warning-text)]">
            {result.missing_information.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4">
        {result.replies.map((reply) => {
          const isEditing = editingIdx === reply.index;
          const effective = getEffectiveReply(reply);
          return (
            <article
              key={reply.index}
              data-testid={`smart-reply-card-${reply.index}`}
              className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge variant="primary">Option {reply.index + 1}</Badge>
                  <span className="text-xs font-semibold text-[var(--color-text-primary)]">
                    {reply.approach}
                  </span>
                </div>
                <span className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
                  {effective.body_text.trim().split(/\s+/).filter(Boolean).length} words
                </span>
              </div>

              {isEditing ? (
                <div className="space-y-2">
                  <label
                    htmlFor={`smart-reply-edit-${reply.index}`}
                    className="sr-only"
                  >
                    Edit reply option {reply.index + 1}
                  </label>
                  <textarea
                    id={`smart-reply-edit-${reply.index}`}
                    rows={6}
                    value={effective.body_text}
                    onChange={(event) =>
                      setEditedBodies((prev) => ({
                        ...prev,
                        [reply.index]: event.target.value,
                      }))
                    }
                    className="w-full rounded-[var(--radius-sm)] border border-[var(--color-primary)] bg-[var(--color-surface)] p-3 text-sm leading-relaxed text-[var(--color-text-primary)] focus:outline-none"
                  />
                  <div className="flex justify-end">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setEditingIdx(null)}
                    >
                      Done editing
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="whitespace-pre-wrap rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5 text-sm leading-relaxed text-[var(--color-text-primary)]">
                  {effective.body_text}
                </div>
              )}

              {reply.notes && (
                <p className="text-xs text-[var(--color-text-muted)]">{reply.notes}</p>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => handleCopy(reply)}
                  leftIcon={
                    copiedIdx === reply.index ? (
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    )
                  }
                >
                  {copiedIdx === reply.index ? 'Copied' : 'Copy Reply'}
                </Button>

                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => setEditingIdx(isEditing ? null : reply.index)}
                  leftIcon={<Edit3 className="h-3.5 w-3.5" aria-hidden="true" />}
                >
                  {isEditing ? 'Preview' : 'Edit before insert'}
                </Button>

                {mode === 'compose' ? (
                  <>
                    <Button
                      type="button"
                      size="sm"
                      variant="primary"
                      onClick={() => onInsertReply?.(effective)}
                      leftIcon={<FileEdit className="h-3.5 w-3.5" aria-hidden="true" />}
                    >
                      Insert in Editor
                    </Button>
                    {typeof onReplaceReply === 'function' && (
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={staleWarning}
                        onClick={() => onReplaceReply(effective)}
                      >
                        Replace Draft Body
                      </Button>
                    )}
                  </>
                ) : (
                  <Button
                    type="button"
                    size="sm"
                    variant="primary"
                    onClick={() => onInsertReply?.(effective)}
                    leftIcon={<FileEdit className="h-3.5 w-3.5" aria-hidden="true" />}
                  >
                    Insert into Compose Email
                  </Button>
                )}
              </div>
            </article>
          );
        })}
      </div>

      <AIResultActions result={result} />
    </div>
  );
}
