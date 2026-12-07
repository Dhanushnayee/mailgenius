import { AlertTriangle, Info, Mic, MicOff } from 'lucide-react';
import { Badge } from '@/components/ui';

export default function MicrophonePermission({ supported, permissionState }) {
  if (!supported) {
    return (
      <div
        role="status"
        className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
      >
        <MicOff className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
        <div>
          <p className="font-semibold">Browser Speech Recognition Unavailable</p>
          <p className="mt-0.5">
            This browser does not expose the Web Speech API (`SpeechRecognition`). You can type or
            paste your transcript directly below to generate an email draft.
          </p>
        </div>
      </div>
    );
  }

  if (permissionState === 'denied') {
    return (
      <div
        role="alert"
        className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-3 text-xs text-[var(--color-error-text)]"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
        <div>
          <p className="font-semibold">Microphone Permission Denied</p>
          <p className="mt-0.5">
            Allow microphone access in your browser site settings and retry, or enter your
            transcript manually below.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
      <span className="inline-flex items-center gap-1.5">
        {permissionState === 'granted' ? (
          <Mic className="h-3.5 w-3.5 text-[var(--color-success-text)]" strokeWidth={1.75} />
        ) : (
          <Info className="h-3.5 w-3.5 text-[var(--color-text-muted)]" strokeWidth={1.75} />
        )}
        {permissionState === 'granted'
          ? 'Microphone access granted for browser speech recognition.'
          : 'Your browser will ask for microphone permission when you click Start Recording.'}
      </span>
      <Badge variant={permissionState === 'granted' ? 'success' : 'neutral'}>
        {permissionState === 'granted' ? 'Mic Ready' : 'Permission Prompt'}
      </Badge>
    </div>
  );
}
