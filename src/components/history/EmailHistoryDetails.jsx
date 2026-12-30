import { Calendar, Edit3, FileText, History, Paperclip, Sparkles, Users } from 'lucide-react';
import {
  DRAFT_SOURCE_LABELS,
  formatRelativeOrShortDate,
} from '../../constants/phase13Management';
import { Badge, Button, Card, CardContent } from '../ui';

export default function EmailHistoryDetails({
  item,
  onOpenCompose,
  onViewVersions,
  onDuplicate,
}) {
  if (!item) return null;

  const recipients = [
    ...(item.to_recipients || []),
    ...(item.cc_recipients || []),
    ...(item.bcc_recipients || []),
  ];

  return (
    <Card>
      <CardContent className="space-y-5 p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--color-border-subtle)] pb-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="secondary">{item.status}</Badge>
              <Badge variant={item.ai_generated ? 'info' : 'default'}>
                {item.ai_generated && <Sparkles className="mr-1 h-3 w-3" />}
                {DRAFT_SOURCE_LABELS[item.source_type] || item.source_type}
              </Badge>
              {item.source_template_name && (
                <Badge variant="default">Template: {item.source_template_name}</Badge>
              )}
              {item.is_deleted && <Badge variant="danger">In Trash</Badge>}
            </div>
            <h2 className="text-xl font-bold text-[var(--color-text-primary)]">
              {item.subject || '(No subject)'}
            </h2>
          </div>

          <div className="flex flex-wrap gap-2">
            {!item.is_deleted && (
              <Button variant="primary" onClick={() => onOpenCompose?.(item)} className="gap-1.5">
                <Edit3 className="h-4 w-4" />
                Continue Editing
              </Button>
            )}
            <Button variant="outline" onClick={() => onViewVersions?.(item)} className="gap-1.5">
              <History className="h-4 w-4" />
              Versions ({item.version_count ?? 0})
            </Button>
            {onDuplicate && (
              <Button variant="outline" onClick={() => onDuplicate(item)}>
                Duplicate
              </Button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 rounded-lg bg-[var(--color-surface-subtle)]/60 p-4 text-xs sm:grid-cols-2">
          <div className="flex items-start gap-2">
            <Users className="mt-0.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <div>
              <p className="font-semibold text-[var(--color-text-primary)]">Recipients</p>
              <p className="text-[var(--color-text-secondary)]">
                {recipients.length > 0 ? recipients.join(', ') : 'No recipients added yet'}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2">
            <Calendar className="mt-0.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <div>
              <p className="font-semibold text-[var(--color-text-primary)]">Timestamps</p>
              <p className="text-[var(--color-text-secondary)]">
                Created {formatRelativeOrShortDate(item.created_at)} · Updated{' '}
                {formatRelativeOrShortDate(item.updated_at)}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2">
            <FileText className="mt-0.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <div>
              <p className="font-semibold text-[var(--color-text-primary)]">Content Metrics</p>
              <p className="text-[var(--color-text-secondary)]">
                {item.word_count || 0} words · {item.character_count || 0} characters · Revision #
                {item.version || 1}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2">
            <Paperclip className="mt-0.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <div>
              <p className="font-semibold text-[var(--color-text-primary)]">Attachments & AI</p>
              <p className="text-[var(--color-text-secondary)]">
                {item.attachment_count || 0} attachments
                {item.ai_metadata?.operations?.length
                  ? ` · AI tools: ${item.ai_metadata.operations.join(', ')}`
                  : ''}
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
            Saved Email Content
          </h3>
          <div className="whitespace-pre-wrap rounded-xl border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] p-4 text-sm leading-relaxed text-[var(--color-text-primary)]">
            {item.body_text || '(Empty email draft)'}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
