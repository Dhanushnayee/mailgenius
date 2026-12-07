import { useRef, useState } from 'react';
import { FileUp, ShieldCheck } from 'lucide-react';
import {
  DOCUMENT_ACCEPTED_EXTENSIONS,
  DOCUMENT_MAX_FILE_SIZE_MB,
  formatBytes,
} from '@/constants/phase17';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from '@/components/ui';

export default function DocumentUpload({ onUpload, uploading = false, onUploaded }) {
  const inputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [title, setTitle] = useState('');
  const [retentionDays, setRetentionDays] = useState('90');
  const [localError, setLocalError] = useState('');

  const handlePick = (file) => {
    setLocalError('');
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = (file.name || '').toLowerCase();
    if (!DOCUMENT_ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      setLocalError('Unsupported format. Allowed: PDF, DOCX, TXT, CSV, XLSX.');
      setSelectedFile(null);
      return;
    }
    if (file.size === 0) {
      setLocalError('The selected document is empty.');
      setSelectedFile(null);
      return;
    }
    if (file.size > DOCUMENT_MAX_FILE_SIZE_MB * 1024 * 1024) {
      setLocalError(`File exceeds the ${DOCUMENT_MAX_FILE_SIZE_MB} MB limit.`);
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
    if (!title.trim()) {
      setTitle(file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim());
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setLocalError('Select a supported document first.');
      return;
    }
    try {
      const created = await onUpload({
        file: selectedFile,
        title,
        retentionDays: Number(retentionDays) || 90,
      });
      setSelectedFile(null);
      setTitle('');
      if (inputRef.current) inputRef.current.value = '';
      if (created && onUploaded) onUploaded(created);
    } catch {
      // Error surfaced via parent banner
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Upload Document</CardTitle>
        <CardDescription>
          Upload PDF, DOCX, TXT, CSV, or XLSX files (up to {DOCUMENT_MAX_FILE_SIZE_MB} MB). Scanned
          image-only PDFs are flagged honestly as requiring OCR without fabricating text.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const dropped = e.dataTransfer?.files?.[0];
              if (dropped) handlePick(dropped);
            }}
            className="flex flex-col items-center justify-center rounded-[var(--radius-md)] border border-dashed border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] px-4 py-6 text-center"
          >
            <FileUp className="mb-2 h-6 w-6 text-[var(--color-text-muted)]" strokeWidth={1.75} />
            <p className="text-sm font-medium text-[var(--color-text)]">
              {selectedFile ? selectedFile.name : 'Drop a document here or choose a file'}
            </p>
            <p className="mt-1 text-xs text-[var(--color-text-muted)]">
              {selectedFile
                ? `${formatBytes(selectedFile.size)} selected`
                : 'Accepted: .pdf, .docx, .txt, .csv, .xlsx · Macro files (.docm/.xlsm) blocked'}
            </p>
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,.txt,.csv,.xlsx"
              aria-label="Choose document file"
              className="sr-only"
              onChange={(e) => handlePick(e.target.files?.[0] || null)}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-3"
              onClick={() => inputRef.current?.click()}
            >
              {selectedFile ? 'Change File' : 'Select Document'}
            </Button>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label htmlFor="doc-title-input" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Document Title
              </label>
              <Input
                id="doc-title-input"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Q4 Vendor Proposal"
                maxLength={200}
              />
            </div>
            <div>
              <label htmlFor="doc-retention-select" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Retention Window
              </label>
              <select
                id="doc-retention-select"
                value={retentionDays}
                onChange={(e) => setRetentionDays(e.target.value)}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
              >
                <option value="7">7 days</option>
                <option value="30">30 days</option>
                <option value="90">90 days (default)</option>
                <option value="180">180 days</option>
                <option value="365">365 days</option>
              </select>
            </div>
          </div>

          {localError && (
            <p role="alert" className="text-xs font-medium text-[var(--color-error-text)]">
              {localError}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="inline-flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} />
              Sent to Gemini only when you trigger Summarize, Ask, Extract, or Compare
            </span>
            <Button type="submit" variant="primary" size="sm" loading={uploading} disabled={!selectedFile}>
              Upload &amp; Extract
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
