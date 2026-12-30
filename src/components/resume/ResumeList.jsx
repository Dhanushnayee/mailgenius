import { FileText, Trash2 } from 'lucide-react';
import {
  formatBytes,
  formatRelativeDate,
  getStatusBadgeVariant,
  getStatusLabel,
} from '@/constants/phase17';
import { Badge, Button, EmptyState, Skeleton } from '@/components/ui';
import { cn } from '@/utils/cn';

export default function ResumeList({
  resumes = [],
  selectedId = '',
  loading = false,
  onSelect,
  onRequestDelete,
}) {
  if (loading) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-20 w-full" />
      </div>
    );
  }

  if (!resumes.length) {
    return (
      <EmptyState
        icon={FileText}
        title="No resumes uploaded yet"
        description="Upload a PDF, DOCX, or TXT resume to extract your profile, check clarity, and match against job descriptions."
      />
    );
  }

  return (
    <div className="divide-y divide-[var(--color-border)] rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
      {resumes.map((resume) => {
        const active = resume.id === selectedId;
        return (
          <div
            key={resume.id}
            className={cn(
              'flex items-start justify-between gap-3 p-3.5 transition-colors',
              active ? 'bg-[var(--color-primary-soft)]/50' : 'hover:bg-[var(--color-surface-subtle)]',
            )}
          >
            <button
              type="button"
              onClick={() => onSelect(resume.id)}
              className="min-w-0 flex-1 text-left"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="truncate text-sm font-semibold text-[var(--color-text)]">
                  {resume.title}
                </span>
                <span className="text-xs text-[var(--color-text-muted)]">v{resume.version_number}</span>
                <Badge variant={getStatusBadgeVariant(resume.processing_status)}>
                  {getStatusLabel(resume.processing_status)}
                </Badge>
              </div>
              <p className="mt-1 truncate text-xs text-[var(--color-text-muted)]">
                {resume.original_filename} · {formatBytes(resume.file_size)} ·{' '}
                {formatRelativeDate(resume.uploaded_at)}
              </p>
              <div className="mt-1.5 flex flex-wrap gap-3 text-xs text-[var(--color-text-secondary)]">
                {resume.latest_quality_score != null && (
                  <span>Quality Est: {resume.latest_quality_score}/100</span>
                )}
                {resume.latest_ats_estimated_score != null && (
                  <span>ATS Est: {resume.latest_ats_estimated_score}/100</span>
                )}
                <span>{resume.analysis_count || 0} saved analyses</span>
              </div>
            </button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              aria-label={`Delete ${resume.title}`}
              onClick={() => onRequestDelete(resume)}
            >
              <Trash2 className="h-3.5 w-3.5 text-[var(--color-text-muted)]" strokeWidth={1.75} />
            </Button>
          </div>
        );
      })}
    </div>
  );
}
