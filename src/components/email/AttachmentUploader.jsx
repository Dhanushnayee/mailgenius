import { useRef, useState } from 'react';
import { Paperclip, Upload } from 'lucide-react';
import { Button, Progress } from '@/components/ui';
import { cn } from '@/utils/cn';
import {
  DEFAULT_ATTACHMENT_LIMITS,
  formatFileSize,
  validateAttachmentFile,
} from '@/utils/emailValidation';

/**
 * Multi-file attachment uploader with drag-and-drop, client pre-validation,
 * and live per-file upload progress reporting.
 */
export default function AttachmentUploader({
  existingAttachments = [],
  onUploadFile,
  disabled = false,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [uploadQueue, setUploadQueue] = useState([]); // [{ id, name, progress }]
  const [errorMessage, setErrorMessage] = useState('');

  const processFiles = async (fileList) => {
    const files = Array.from(fileList || []);
    if (files.length === 0 || disabled) {
      return;
    }

    setErrorMessage('');
    let simulatedAttachments = [...existingAttachments];

    for (const file of files) {
      const check = validateAttachmentFile(file, simulatedAttachments, DEFAULT_ATTACHMENT_LIMITS);
      if (!check.valid) {
        setErrorMessage(check.error);
        continue;
      }

      const queueId = `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setUploadQueue((prev) => [...prev, { id: queueId, name: file.name, progress: 5 }]);

      try {
        const uploaded = await onUploadFile(file, (percent) => {
          setUploadQueue((prev) =>
            prev.map((item) => (item.id === queueId ? { ...item, progress: percent } : item)),
          );
        });
        if (uploaded) {
          simulatedAttachments = [...simulatedAttachments, uploaded];
        }
      } catch (err) {
        setErrorMessage(
          err?.message || `Failed to upload "${file.name}". Please check the file type and size.`,
        );
      } finally {
        setUploadQueue((prev) => prev.filter((item) => item.id !== queueId));
      }
    }
  };

  const handleFileInputChange = async (event) => {
    const selected = event.target.files;
    await processFiles(selected);
    event.target.value = '';
  };

  const handleDrop = async (event) => {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    await processFiles(event.dataTransfer?.files);
  };

  return (
    <div className="space-y-2.5">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={cn(
          'flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-dashed px-3.5 py-2.5 transition-colors',
          dragging
            ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)]'
            : 'border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)]',
          disabled && 'opacity-60',
        )}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <Paperclip
            className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div className="min-w-0">
            <p className="text-xs font-medium text-[var(--color-text-primary)]">
              Attach files to local draft
            </p>
            <p className="text-[11px] text-[var(--color-text-muted)]">
              PDF, Office docs, TXT, CSV, images, ZIP · up to{' '}
              {formatFileSize(DEFAULT_ATTACHMENT_LIMITS.maxFileSizeBytes)} per file
            </p>
          </div>
        </div>

        <input
          ref={inputRef}
          type="file"
          multiple
          disabled={disabled}
          onChange={handleFileInputChange}
          aria-label="Choose attachment files"
          className="sr-only"
          accept=".pdf,.doc,.docx,.txt,.rtf,.csv,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.gif,.webp,.zip"
        />

        <Button
          type="button"
          size="xs"
          variant="outline"
          disabled={disabled}
          leftIcon={<Upload className="h-3.5 w-3.5" strokeWidth={1.75} />}
          onClick={() => inputRef.current?.click()}
        >
          Add files
        </Button>
      </div>

      {uploadQueue.length > 0 && (
        <div className="space-y-2" aria-live="polite">
          {uploadQueue.map((item) => (
            <div
              key={item.id}
              className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
            >
              <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                <span className="truncate font-medium text-[var(--color-text-primary)]">
                  Uploading {item.name}
                </span>
                <span className="shrink-0 text-[var(--color-text-muted)] tabular-nums">
                  {item.progress}%
                </span>
              </div>
              <Progress value={item.progress} />
            </div>
          ))}
        </div>
      )}

      {errorMessage && (
        <p role="alert" className="text-xs text-[var(--color-error-text)]">
          {errorMessage}
        </p>
      )}
    </div>
  );
}
