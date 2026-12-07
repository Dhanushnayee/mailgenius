import { Edit3, FileText, History, LayoutTemplate, Sparkles, Star } from 'lucide-react';
import { formatRelativeOrShortDate } from '../../constants/phase13Management';
import { Badge, Button, Card, CardContent } from '../ui';

function HighlightText({ text = '', terms = [] }) {
  if (!text || !terms.length) return <>{text}</>;
  const escaped = terms
    .filter(Boolean)
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  if (!escaped.length) return <>{text}</>;

  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = String(text).split(regex);
  return (
    <>
      {parts.map((part, idx) =>
        terms.some((t) => t.toLowerCase() === part.toLowerCase()) ? (
          <mark
            key={idx}
            className="rounded bg-amber-100 px-0.5 text-amber-950 dark:bg-amber-900/50 dark:text-amber-200"
          >
            {part}
          </mark>
        ) : (
          <span key={idx}>{part}</span>
        )
      )}
    </>
  );
}

export default function EmailSearchResults({
  items = [],
  terms = [],
  onOpenDraft,
  onOpenVersions,
  onEditTemplate,
  onPreviewTemplate,
}) {
  return (
    <div className="space-y-3">
      {items.map((item) => {
        const isTemplate = item.result_type === 'template';
        return (
          <Card key={`${item.result_type}-${item.id}`} className="transition-shadow hover:shadow-sm">
            <CardContent className="p-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={isTemplate ? 'primary' : 'secondary'} size="sm" className="gap-1">
                      {isTemplate ? (
                        <LayoutTemplate className="h-3 w-3" />
                      ) : (
                        <FileText className="h-3 w-3" />
                      )}
                      {isTemplate ? 'Template' : 'Draft'}
                    </Badge>

                    {item.category_label || item.category ? (
                      <Badge variant="default" size="sm">
                        {item.category_label || item.category}
                      </Badge>
                    ) : null}

                    {item.ai_generated && (
                      <Badge variant="info" size="sm" className="gap-1">
                        <Sparkles className="h-3 w-3" />
                        AI Assisted
                      </Badge>
                    )}

                    {item.is_favorite && (
                      <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-500" />
                    )}

                    {item.is_archived && (
                      <Badge variant="warning" size="sm">
                        Archived
                      </Badge>
                    )}
                  </div>

                  <h3 className="text-base font-semibold text-[var(--color-text-primary)]">
                    <HighlightText text={item.title || '(No subject)'} terms={terms} />
                  </h3>

                  {isTemplate && item.subject && (
                    <p className="text-xs font-medium text-[var(--color-text-secondary)]">
                      Subject: <HighlightText text={item.subject} terms={terms} />
                    </p>
                  )}

                  {item.snippet && (
                    <p className="line-clamp-2 text-sm text-[var(--color-text-secondary)]">
                      <HighlightText text={item.snippet} terms={terms} />
                    </p>
                  )}

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--color-text-muted)]">
                    {!isTemplate && item.to_recipients?.length > 0 && (
                      <span>To: {item.to_recipients.slice(0, 2).join(', ')}</span>
                    )}
                    {Array.isArray(item.tags) && item.tags.length > 0 && (
                      <span>Tags: {item.tags.map((t) => `#${t}`).join(' ')}</span>
                    )}
                    <span>{item.word_count || 0} words</span>
                    <span>Updated {formatRelativeOrShortDate(item.updated_at)}</span>
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  {isTemplate ? (
                    <>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => onPreviewTemplate?.(item)}
                      >
                        Use / Preview
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => onEditTemplate?.(item)}
                        className="gap-1"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit
                      </Button>
                    </>
                  ) : (
                    <>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => onOpenDraft?.(item)}
                        className="gap-1"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Open Draft
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => onOpenVersions?.(item)}
                        className="gap-1"
                      >
                        <History className="h-3.5 w-3.5" />
                        Versions ({item.version_count ?? 0})
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
