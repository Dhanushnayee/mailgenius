import { Paperclip, Sparkles } from 'lucide-react';
import {
  DRAFT_SOURCE_LABELS,
  formatRelativeOrShortDate,
} from '../../constants/phase13Management';
import { Badge, Card, CardContent } from '../ui';
import EmailHistoryActions from './EmailHistoryActions';

export default function EmailHistoryList({
  items = [],
  density = 'list',
  actionId = null,
  onSelectDetail,
  onOpenCompose,
  onViewVersions,
  onToggleFavorite,
  onDuplicate,
  onArchive,
  onRestore,
  onDelete,
  onSearchRelated,
}) {
  return (
    <div className={density === 'compact' ? 'space-y-2' : 'space-y-3'}>
      {items.map((item) => {
        const toPreview =
          item.to_recipients && item.to_recipients.length > 0
            ? item.to_recipients.slice(0, 2).join(', ') +
              (item.to_recipients.length > 2 ? ` +${item.to_recipients.length - 2}` : '')
            : 'No recipients';

        return (
          <Card key={item.id} className="transition-shadow hover:shadow-sm">
            <CardContent className={density === 'compact' ? 'p-3' : 'p-4'}>
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => onSelectDetail?.(item)}
                      className="truncate text-left text-base font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] hover:underline"
                    >
                      {item.subject || '(No subject)'}
                    </button>

                    <Badge variant={item.is_deleted ? 'danger' : 'secondary'} size="sm">
                      {item.is_deleted ? 'Trash' : item.status}
                    </Badge>

                    {item.ai_generated && (
                      <Badge variant="info" size="sm" className="gap-1">
                        <Sparkles className="h-3 w-3" />
                        {DRAFT_SOURCE_LABELS[item.source_type] || 'AI Assisted'}
                      </Badge>
                    )}

                    {item.source_template_name && (
                      <Badge variant="default" size="sm">
                        Template: {item.source_template_name}
                      </Badge>
                    )}

                    {(item.attachment_count || 0) > 0 && (
                      <span className="inline-flex items-center gap-1 text-xs text-[var(--color-text-muted)]">
                        <Paperclip className="h-3 w-3" />
                        {item.attachment_count}
                      </span>
                    )}
                  </div>

                  {density !== 'compact' && (
                    <p className="line-clamp-2 text-sm text-[var(--color-text-secondary)]">
                      {item.snippet || 'Empty email draft'}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--color-text-muted)]">
                    <span>To: {toPreview}</span>
                    <span>{item.word_count || 0} words</span>
                    <span>Updated {formatRelativeOrShortDate(item.updated_at)}</span>
                  </div>
                </div>

                <EmailHistoryActions
                  item={item}
                  busy={actionId === item.id}
                  onOpenCompose={onOpenCompose}
                  onViewVersions={onViewVersions}
                  onToggleFavorite={onToggleFavorite}
                  onDuplicate={onDuplicate}
                  onArchive={onArchive}
                  onRestore={onRestore}
                  onDelete={onDelete}
                  onSearchRelated={onSearchRelated}
                />
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
