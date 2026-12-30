import { AlertTriangle, CheckCircle2, Lock, RefreshCw, ScanText } from 'lucide-react';
import { OCR_LIMITATION_NOTE, getStatusBadgeVariant, getStatusLabel } from '@/constants/phase17';
import { Badge, Button } from '@/components/ui';

export default function DocumentProcessingStatus({ document, onRefresh }) {
  if (!document) return null;
  const status = document.processing_status;

  if (status === 'completed') {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-3 py-2 text-xs text-[var(--color-success-text)]">
        <span className="inline-flex items-center gap-1.5">
          <CheckCircle2 className="h-4 w-4 shrink-0" strokeWidth={1.75} />
          Extracted {(document.extracted_text_length || 0).toLocaleString()} characters across{' '}
          {document.page_count} page(s) and {document.chunk_count} retrieval chunk(s).
        </span>
        <Badge variant="success">Ready for AI</Badge>
      </div>
    );
  }

  if (status === 'ocr_required') {
    return (
      <div
        role="alert"
        className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
      >
        <ScanText className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
        <div className="space-y-1">
          <p className="font-semibold">OCR Required — Scanned or Image-Only PDF</p>
          <p>{document.safe_error_message || OCR_LIMITATION_NOTE}</p>
        </div>
      </div>
    );
  }

  if (status === 'password_protected') {
    return (
      <div
        role="alert"
        className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
      >
        <Lock className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
        <div>
          <p className="font-semibold">Password-Protected PDF</p>
          <p>
            {document.safe_error_message ||
              'Remove the password protection from this PDF and upload it again.'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]"
    >
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-4 w-4 text-[var(--color-warning-text)]" strokeWidth={1.75} />
        <Badge variant={getStatusBadgeVariant(status)}>{getStatusLabel(status)}</Badge>
        <span>{document.safe_error_message || 'Document extraction has not completed.'}</span>
      </div>
      {onRefresh && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          leftIcon={<RefreshCw className="h-3 w-3" strokeWidth={1.75} />}
          onClick={onRefresh}
        >
          Refresh
        </Button>
      )}
    </div>
  );
}
