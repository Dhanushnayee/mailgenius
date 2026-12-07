import { useRef } from 'react';
import { Mic, Pause, Play, RotateCcw, Square, Upload } from 'lucide-react';
import { AUDIO_ACCEPTED_EXTENSIONS } from '@/constants/phase17';
import { Button } from '@/components/ui';
import VoiceRecordingStatus from './VoiceRecordingStatus';

export default function VoiceRecorder({
  supported,
  status,
  isRecording,
  isPaused,
  elapsedSeconds,
  serverTranscription,
  transcribingAudio = false,
  onStart,
  onPause,
  onResume,
  onStop,
  onRetry,
  onUploadAudio,
}) {
  const audioInputRef = useRef(null);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
      <div className="flex flex-wrap items-center gap-2">
        {!isRecording && !isPaused && (
          <Button
            type="button"
            variant="primary"
            size="sm"
            disabled={!supported}
            leftIcon={<Mic className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={onStart}
          >
            Start Recording
          </Button>
        )}

        {isRecording && (
          <>
            <Button
              type="button"
              variant="outline"
              size="sm"
              leftIcon={<Pause className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={onPause}
            >
              Pause
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              leftIcon={<Square className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={onStop}
            >
              Stop
            </Button>
          </>
        )}

        {isPaused && (
          <>
            <Button
              type="button"
              variant="primary"
              size="sm"
              leftIcon={<Play className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={onResume}
            >
              Resume
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              leftIcon={<Square className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={onStop}
            >
              Stop
            </Button>
          </>
        )}

        {status === 'error' && supported && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={onRetry}
          >
            Retry
          </Button>
        )}

        {serverTranscription?.enabled && (
          <>
            <input
              ref={audioInputRef}
              type="file"
              accept={AUDIO_ACCEPTED_EXTENSIONS.join(',')}
              aria-label="Upload audio recording for transcription"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file && onUploadAudio) {
                  onUploadAudio(file);
                }
                if (audioInputRef.current) audioInputRef.current.value = '';
              }}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={transcribingAudio}
              leftIcon={<Upload className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={() => audioInputRef.current?.click()}
            >
              Transcribe Audio File
            </Button>
          </>
        )}
      </div>

      <VoiceRecordingStatus status={status} elapsedSeconds={elapsedSeconds} />
    </div>
  );
}
