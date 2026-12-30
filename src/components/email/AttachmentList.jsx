import { Download, FileArchive, FileImage, FileSpreadsheet, FileText, Paperclip, Trash2 } from 'lucide-react';
import { emailService } from '@/services/emailService';
import { resolveBackendUrl } from '@/utils/env';
import { formatFileSize, getFileExtension } from '@/utils/emailValidation';

function getAttachmentIcon(filename) {
  const ext = getFileExtension(filename);
  if (['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(ext)) return FileImage;
  if (['xls', 'xlsx', 'csv'].includes(ext)) return FileSpreadsheet;
  if (ext === 'zip') return FileArchive;
  if (['pdf', 'doc', 'docx', 'txt', 'rtf'].includes(ext)) return FileText;
  return Paperclip;
}

/**
 * Renders uploaded draft attachments with size, authenticated download link, and optional remove action.
 */
export default function AttachmentList({
  attachments = [],
  onRemove = null,
  removingId = null,
  compact = false,
}) {
  if (!attachments || attachments.length === 0) {
    return null;
  }

  return (
    <ul className={compact ? 'space-y-1.5' : 'grid gap-2 sm:grid-cols-2'} aria-label="Email attachments">
      {attachments.map((attachment) => {
        const Icon = getAttachmentIcon(attachment.original_filename);
        const downloadUrl = attachment.download_url
          ? resolveBackendUrl(attachment.download_url)
          : emailService.getAttachmentDownloadUrl(attachment.id);
        const isRemoving = removingId === attachment.id;

        return (
          <li
            key={attachment.id}
            className="flex items-center justify-between gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2"
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)]">
                <Icon className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p
                  className="truncate text-xs font-medium text-[var(--color-text-primary)]"
                  title={attachment.original_filename}
                >
                  {attachment.original_filename}
                </p>
                <p className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
                  {formatFileSize(attachment.file_size)}
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1">
              <a
                href={downloadUrl}
                target="_blank"
                rel="noopener noreferrer"
                download={attachment.original_filename}
                aria-label={`Download ${attachment.original_filename}`}
                title="Download attachment"
                className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              >
                <Download className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              </a>

              {typeof onRemove === 'function' && (
                <button
                  type="button"
                  disabled={isRemoving}
                  onClick={() => onRemove(attachment)}
                  aria-label={`Remove ${attachment.original_filename}`}
                  title="Remove attachment"
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-error-soft)] hover:text-[var(--color-error-text)] disabled:opacity-40"
                >
                  <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                </button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
