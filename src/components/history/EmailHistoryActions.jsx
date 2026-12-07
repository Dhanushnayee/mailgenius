import {
  Archive,
  Copy,
  Edit3,
  History,
  RotateCcw,
  Search,
  Star,
  Trash2,
} from 'lucide-react';
import { Button } from '../ui';

export default function EmailHistoryActions({
  item,
  busy = false,
  onOpenCompose,
  onViewVersions,
  onToggleFavorite,
  onDuplicate,
  onArchive,
  onRestore,
  onDelete,
  onSearchRelated,
}) {
  const isTrashed = Boolean(item.is_deleted || item.deleted_at);
  const isArchived = Boolean(item.is_archived || item.status === 'archived');

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {!isTrashed && (
        <Button
          size="sm"
          variant="primary"
          disabled={busy}
          onClick={() => onOpenCompose?.(item)}
          className="gap-1"
        >
          <Edit3 className="h-3.5 w-3.5" />
          Open
        </Button>
      )}

      <Button
        size="sm"
        variant="outline"
        disabled={busy}
        onClick={() => onViewVersions?.(item)}
        className="gap-1"
        title="View version history"
      >
        <History className="h-3.5 w-3.5" />
        Versions ({item.version_count ?? 0})
      </Button>

      {!isTrashed && (
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          onClick={() => onToggleFavorite?.(item)}
          aria-label={item.is_favorite ? 'Remove favorite' : 'Favorite email'}
          title={item.is_favorite ? 'Unfavorite' : 'Favorite'}
        >
          <Star
            className={`h-3.5 w-3.5 ${
              item.is_favorite ? 'fill-amber-400 text-amber-500' : ''
            }`}
          />
        </Button>
      )}

      {!isTrashed && (
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          onClick={() => onDuplicate?.(item)}
          aria-label={`Duplicate ${item.subject || 'draft'}`}
          title="Duplicate draft"
        >
          <Copy className="h-3.5 w-3.5" />
        </Button>
      )}

      {isTrashed || isArchived ? (
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() => onRestore?.(item)}
          className="gap-1"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Restore
        </Button>
      ) : (
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          onClick={() => onArchive?.(item)}
          aria-label={`Archive ${item.subject || 'draft'}`}
          title="Archive draft"
        >
          <Archive className="h-3.5 w-3.5" />
        </Button>
      )}

      {onSearchRelated && item.subject && (
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          onClick={() => onSearchRelated(item)}
          aria-label="Search related emails"
          title="Search related emails"
        >
          <Search className="h-3.5 w-3.5" />
        </Button>
      )}

      <Button
        size="sm"
        variant="ghost"
        disabled={busy}
        onClick={() => onDelete?.(item, { permanent: isTrashed })}
        aria-label={isTrashed ? 'Permanently delete draft' : 'Move draft to Trash'}
        title={isTrashed ? 'Delete permanently' : 'Move to Trash'}
        className="text-red-600 hover:bg-red-50 hover:text-red-700 dark:text-red-400 dark:hover:bg-red-950/40"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </Button>
    </div>
  );
}
