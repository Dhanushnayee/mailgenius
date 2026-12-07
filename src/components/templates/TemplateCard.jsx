import {
  Archive,
  ArchiveRestore,
  Copy,
  Edit3,
  Eye,
  Send,
  Star,
  Tag,
  Trash2,
} from 'lucide-react';
import { formatRelativeOrShortDate } from '../../constants/phase13Management';
import { Badge, Button, Card, CardContent } from '../ui';

export default function TemplateCard({
  template,
  busy = false,
  onUse,
  onPreview,
  onEdit,
  onDuplicate,
  onToggleFavorite,
  onToggleArchive,
  onDelete,
}) {
  const variableCount = template.variables?.length || 0;

  return (
    <Card className="flex flex-col justify-between transition-shadow hover:shadow-md">
      <CardContent className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge variant="secondary" size="sm">
                {template.category_label || template.category}
              </Badge>
              {template.is_archived && (
                <Badge variant="warning" size="sm">
                  Archived
                </Badge>
              )}
              {variableCount > 0 && (
                <Badge variant="info" size="sm">
                  {variableCount} {variableCount === 1 ? 'variable' : 'variables'}
                </Badge>
              )}
            </div>
            <h3 className="mt-1.5 truncate text-base font-semibold text-[var(--color-text-primary)]">
              {template.name}
            </h3>
            {template.description && (
              <p className="mt-0.5 line-clamp-2 text-xs text-[var(--color-text-secondary)]">
                {template.description}
              </p>
            )}
          </div>

          <button
            type="button"
            disabled={busy}
            onClick={() => onToggleFavorite?.(template)}
            aria-label={template.is_favorite ? 'Remove from favorites' : 'Add to favorites'}
            className="rounded-lg p-1.5 text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-subtle)] hover:text-amber-500 disabled:opacity-50"
          >
            <Star
              className={`h-4 w-4 ${
                template.is_favorite ? 'fill-amber-400 text-amber-500' : ''
              }`}
            />
          </button>
        </div>

        <div className="rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/60 p-2.5 text-xs">
          <p className="truncate font-medium text-[var(--color-text-primary)]">
            Subject: {template.subject || '(No default subject)'}
          </p>
          <p className="mt-1 line-clamp-2 text-[var(--color-text-secondary)]">
            {template.snippet || template.body_text || 'Empty template body'}
          </p>
        </div>

        {Array.isArray(template.tags) && template.tags.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <Tag className="h-3 w-3 text-[var(--color-text-muted)]" />
            {template.tags.slice(0, 4).map((tag) => (
              <span
                key={tag}
                className="rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[11px] text-[var(--color-text-secondary)]"
              >
                #{tag}
              </span>
            ))}
            {template.tags.length > 4 && (
              <span className="text-[11px] text-[var(--color-text-muted)]">
                +{template.tags.length - 4} more
              </span>
            )}
          </div>
        )}

        <div className="mt-auto flex items-center justify-between border-t border-[var(--color-border-subtle)] pt-2.5 text-[11px] text-[var(--color-text-muted)]">
          <span>Updated {formatRelativeOrShortDate(template.updated_at)}</span>
          <span>Used {template.usage_count || 0}×</span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <Button
            size="sm"
            variant="primary"
            disabled={busy}
            onClick={() => onUse?.(template)}
            className="gap-1.5"
          >
            <Send className="h-3.5 w-3.5" />
            Use
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => onPreview?.(template)}
            className="gap-1"
          >
            <Eye className="h-3.5 w-3.5" />
            Preview
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={busy}
            onClick={() => onEdit?.(template)}
            aria-label={`Edit ${template.name}`}
            title="Edit template"
          >
            <Edit3 className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={busy}
            onClick={() => onDuplicate?.(template)}
            aria-label={`Duplicate ${template.name}`}
            title="Duplicate template"
          >
            <Copy className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={busy}
            onClick={() => onToggleArchive?.(template)}
            aria-label={template.is_archived ? `Unarchive ${template.name}` : `Archive ${template.name}`}
            title={template.is_archived ? 'Restore from archive' : 'Archive template'}
          >
            {template.is_archived ? (
              <ArchiveRestore className="h-3.5 w-3.5" />
            ) : (
              <Archive className="h-3.5 w-3.5" />
            )}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={busy}
            onClick={() => onDelete?.(template)}
            aria-label={`Delete ${template.name}`}
            title="Delete template"
            className="text-red-600 hover:bg-red-50 hover:text-red-700 dark:text-red-400 dark:hover:bg-red-950/40"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
