import { Badge } from '@/components/ui';

function formatElapsed(seconds) {
  const s = Math.max(0, Math.floor(seconds || 0));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(mins).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

export default function VoiceRecordingStatus({ status = 'idle', elapsedSeconds = 0 }) {
  const isRecording = status === 'recording';
  const isPaused = status === 'paused';

  return (
    <div className="flex items-center gap-2.5 text-xs" aria-live="polite">
      <Badge
        variant={
          isRecording
            ? 'error'
            : isPaused
              ? 'warning'
              : status === 'error'
                ? 'error'
                : 'neutral'
        }
      >
        {isRecording
          ? 'Recording'
          : isPaused
            ? 'Paused'
            : status === 'error'
              ? 'Error'
              : 'Idle'}
      </Badge>
      <span className="font-mono tabular-nums text-[var(--color-text-secondary)]">
        {formatElapsed(elapsedSeconds)}
      </span>
    </div>
  );
}
