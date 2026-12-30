import { Clock, GitCompare, RotateCcw, Trash2 } from 'lucide-react';
import {
  formatRelativeOrShortDate,
  VERSION_SOURCE_LABELS,
} from '../../constants/phase13Management';
import { Badge, Button, Card, CardContent } from '../ui';

export default function VersionCard({
  version,
  isLatest = false,
  selectedForCompare = false,
  disabled = false,
  onCompareWithCurrent,
  onSelectForCompare,
  onRestore,
  onDelete,
}) {
  return (
    <Card
      className={`transition-all ${
        selectedForCompare
          ? 'border-[var(--color-brand-primary)] ring-1 ring-[var(--color-brand-primary)]'
          : ''
      }`}
    >
      <CardContent className="space-y-2.5 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-sm font-bold text-[var(--color-text-primary)]">
                Version {version.version_number}
              </span>
              {isLatest && (
                <Badge variant="success" size="sm">
                  Latest
                </Badge>
              )}
              <Badge variant="secondary" size="sm">
                {version.change_source_label ||
                  VERSION_SOURCE_LABELS[version.change_source] ||
                  version.change_source}
              </Badge>
            </div>
            {version.change_description && (
              <p className="text-xs text-[var(--color-text-secondary)]">
                {version.change_description}
              </p>
            )}
          </div>

          <div className="flex items-center gap-1 text-xs text-[var(--color-text-muted)]">
            <Clock className="h-3.5 w-3.5" />
            <span>{formatRelativeOrShortDate(version.created_at)}</span>
          </div>
        </div>

        <div className="rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/50 p-2.5 text-xs">
          <p className="truncate font-medium text-[var(--color-text-primary)]">
            Subject: {version.subject_snapshot || '(No subject)'}
          </p>
          <p className="mt-1 line-clamp-2 text-[var(--color-text-secondary)]">
            {version.snippet || version.body_text_snapshot || '(Empty body)'}
          </p>
          <p className="mt-1.5 text-[11px] text-[var(--color-text-muted)]">
            {version.word_count || 0} words · {version.character_count || 0} characters
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <Button
            size="sm"
            variant="outline"
            disabled={disabled}
            onClick={() => onCompareWithCurrent?.(version)}
            className="gap-1"
          >
            <GitCompare className="h-3.5 w-3.5" />
            Compare with Current
          </Button>
          {onSelectForCompare && (
            <Button
              size="sm"
              variant={selectedForCompare ? 'primary' : 'ghost'}
              disabled={disabled}
              onClick={() => onSelectForCompare(version)}
            >
              {selectedForCompare ? 'Selected' : 'Select for Diff'}
            </Button>
          )}
          <Button
            size="sm"
            variant="outline"
            disabled={disabled}
            onClick={() => onRestore?.(version)}
            className="gap-1"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Restore
          </Button>
          {!isLatest && onDelete && (
            <Button
              size="sm"
              variant="ghost"
              disabled={disabled}
              onClick={() => onDelete(version)}
              aria-label={`Delete version ${version.version_number}`}
              className="text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
