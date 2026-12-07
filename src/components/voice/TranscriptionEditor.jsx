import { useState } from 'react';
import { Check, Copy, Trash2 } from 'lucide-react';
import { Button, Textarea } from '@/components/ui';

export default function TranscriptionEditor({
  transcript = '',
  interimTranscript = '',
  isRtl = false,
  onChange,
  onClear,
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!transcript.trim() || !navigator.clipboard?.writeText) return;
    try {
      await navigator.clipboard.writeText(transcript);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard blocked in iframe
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label
          htmlFor="voice-transcript-textarea"
          className="text-xs font-medium text-[var(--color-text-secondary)]"
        >
          Final Editable Transcript ({transcript.length.toLocaleString()} / 10,000 chars)
        </label>
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={!transcript.trim()}
            leftIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            onClick={handleCopy}
          >
            {copied ? 'Copied' : 'Copy'}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={!transcript && !interimTranscript}
            leftIcon={<Trash2 className="h-3.5 w-3.5" />}
            onClick={onClear}
          >
            Clear
          </Button>
        </div>
      </div>

      <Textarea
        id="voice-transcript-textarea"
        dir={isRtl ? 'rtl' : 'ltr'}
        rows={6}
        value={transcript}
        maxLength={10000}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Final recognized speech appears here. You can also edit, type, or paste your dictated note directly before generating an email."
      />

      {interimTranscript && (
        <div
          aria-live="polite"
          className="rounded-[var(--radius-md)] border border-dashed border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs italic text-[var(--color-text-muted)]"
        >
          Live interim (unfinalized): {interimTranscript}
        </div>
      )}
    </div>
  );
}
