import { useRef, useState } from 'react';
import { FileUp, ShieldCheck } from 'lucide-react';
import {
  RESUME_ACCEPTED_EXTENSIONS,
  RESUME_MAX_FILE_SIZE_MB,
  formatBytes,
} from '@/constants/phase17';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from '@/components/ui';

export default function ResumeUpload({
  resumes = [],
  onUpload,
  uploading = false,
  onUploaded,
}) {
  const inputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [title, setTitle] = useState('');
  const [parentResumeId, setParentResumeId] = useState('');
  const [localError, setLocalError] = useState('');

  const handleFilePick = (file) => {
    setLocalError('');
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = (file.name || '').toLowerCase();
    const validExt = RESUME_ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setLocalError('Unsupported format. Upload a PDF, DOCX, or TXT resume.');
      setSelectedFile(null);
      return;
    }
    if (file.size === 0) {
      setLocalError('The selected file is empty.');
      setSelectedFile(null);
      return;
    }
    if (file.size > RESUME_MAX_FILE_SIZE_MB * 1024 * 1024) {
      setLocalError(`File exceeds the ${RESUME_MAX_FILE_SIZE_MB} MB maximum size limit.`);
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
    if (!title.trim()) {
      setTitle(file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim());
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!selectedFile) {
      setLocalError('Select a PDF, DOCX, or TXT resume to upload.');
      return;
    }
    try {
      const created = await onUpload({
        file: selectedFile,
        title,
        parentResumeId: parentResumeId || null,
      });
      setSelectedFile(null);
      setTitle('');
      setParentResumeId('');
      if (inputRef.current) inputRef.current.value = '';
      if (created && onUploaded) onUploaded(created);
    } catch {
      // Error banner handled by parent hook
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Upload Resume</CardTitle>
        <CardDescription>
          Upload PDF, DOCX, or TXT files up to {RESUME_MAX_FILE_SIZE_MB} MB. Files are validated and
          stored privately; text is extracted first and AI analysis runs only when you trigger it.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const dropped = e.dataTransfer?.files?.[0];
              if (dropped) handleFilePick(dropped);
            }}
            className="flex flex-col items-center justify-center rounded-[var(--radius-md)] border border-dashed border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] px-4 py-6 text-center"
          >
            <FileUp className="mb-2 h-6 w-6 text-[var(--color-text-muted)]" strokeWidth={1.75} />
            <p className="text-sm font-medium text-[var(--color-text)]">
              {selectedFile ? selectedFile.name : 'Drop a resume here or choose a file'}
            </p>
            <p className="mt-1 text-xs text-[var(--color-text-muted)]">
              {selectedFile
                ? `${formatBytes(selectedFile.size)} selected`
                : 'Accepted: .pdf, .docx, .txt (text-selectable PDFs recommended)'}
            </p>
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,.txt,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              aria-label="Choose resume file"
              className="sr-only"
              onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-3"
              onClick={() => inputRef.current?.click()}
            >
              {selectedFile ? 'Change File' : 'Select Resume File'}
            </Button>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="resume-title-input" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Display Title
              </label>
              <Input
                id="resume-title-input"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Senior Backend Engineer Resume"
                maxLength={200}
              />
            </div>
            <div>
              <label htmlFor="resume-parent-select" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                New Version Of (Optional)
              </label>
              <select
                id="resume-parent-select"
                value={parentResumeId}
                onChange={(e) => setParentResumeId(e.target.value)}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
              >
                <option value="">Standalone new resume (v1)</option>
                {resumes.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title} (v{item.version_number})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {localError && (
            <p role="alert" className="text-xs font-medium text-[var(--color-error-text)]">
              {localError}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="inline-flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} />
              Private user-only storage with 90-day default retention
            </span>
            <Button type="submit" variant="primary" size="sm" loading={uploading} disabled={!selectedFile}>
              Upload &amp; Extract Text
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
