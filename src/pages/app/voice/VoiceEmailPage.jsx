import { useState } from 'react';
import { AlertTriangle, FileText, FolderOpen, ShieldCheck, Sparkles } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useVoiceTranscription } from '@/hooks/useVoiceTranscription';
import { useVoiceEmail } from '@/hooks/useVoiceEmail';
import PageHeader from '@/components/layout/PageHeader';
import MicrophonePermission from '@/components/voice/MicrophonePermission';
import SpeechLanguageSelector from '@/components/voice/SpeechLanguageSelector';
import VoiceRecorder from '@/components/voice/VoiceRecorder';
import TranscriptionEditor from '@/components/voice/TranscriptionEditor';
import VoiceEmailOptions from '@/components/voice/VoiceEmailOptions';
import VoiceEmailPreview from '@/components/voice/VoiceEmailPreview';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

export default function VoiceEmailPage() {
  useDocumentTitle('Voice-to-Email');
  const { preferences } = useUserProfile();

  const [languageCode, setLanguageCode] = useState('en-US');
  const [options, setOptions] = useState({
    purpose: 'professional',
    tone: preferences?.default_email_tone || 'professional',
    formality: 'balanced',
    length: 'medium',
    recipientContext: '',
    additionalInstructions: '',
    includeSubject: true,
  });

  const {
    languages,
    serverTranscription,
    privacyDisclosure,
    generating,
    transcribingAudio,
    error: aiError,
    generatedDraft,
    clearError: clearAiError,
    clearDraft,
    transcribeUploadedAudio,
    generateDraft,
  } = useVoiceEmail();

  const {
    supported,
    permissionState,
    status,
    isRecording,
    isPaused,
    transcript,
    interimTranscript,
    errorMessage: speechError,
    elapsedSeconds,
    setTranscript,
    startRecording,
    pauseRecording,
    resumeRecording,
    stopRecording,
    clearTranscript,
    clearError: clearSpeechError,
  } = useVoiceTranscription({ languageCode });

  const activeLanguage = languages.find((lang) => lang.code === languageCode) || languages[0];
  const isRtl = Boolean(activeLanguage?.rtl || languageCode.toLowerCase().startsWith('ur'));

  const handleUploadAudio = async (file) => {
    try {
      const data = await transcribeUploadedAudio({ audioFile: file, languageCode });
      const returnedText = (data?.transcript || '').trim();
      if (returnedText) {
        setTranscript((prev) => {
          const base = prev.trim();
          return base ? `${base}\n${returnedText}` : returnedText;
        });
      }
    } catch {
      // Error surfaced via aiError banner
    }
  };

  const handleGenerate = async () => {
    clearSpeechError();
    try {
      await generateDraft({
        transcript,
        languageCode,
        purpose: options.purpose,
        tone: options.tone,
        formality: options.formality,
        length: options.length,
        recipientContext: options.recipientContext,
        additionalInstructions: options.additionalInstructions,
        includeSubject: options.includeSubject,
      });
    } catch {
      // Error surfaced via aiError banner
    }
  };

  const handleRetryRecording = () => {
    clearSpeechError();
    clearAiError();
    stopRecording();
    clearTranscript();
    clearDraft();
  };

  const handleClearTranscript = () => {
    clearTranscript();
    clearDraft();
  };

  const combinedError = aiError || speechError;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Voice-to-Email"
        description="Dictate rough voice notes using your browser speech engine or paste a transcript, edit it, and generate a structured email draft for review in Compose."
        breadcrumbs={[{ label: 'Productivity' }, { label: 'Voice-to-Email' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              to="/app/document-ai"
              variant="outline"
              size="sm"
              leftIcon={<FolderOpen className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Document AI
            </Button>
            <Button
              to="/app/email/compose"
              variant="outline"
              size="sm"
              leftIcon={<FileText className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Open Compose
            </Button>
          </div>
        }
      />

      <div
        role="note"
        className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]"
      >
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-primary)]" strokeWidth={1.75} />
        <div>
          <p className="font-medium text-[var(--color-text-primary)]">
            Audio privacy &amp; review-before-send safeguard
          </p>
          <p className="mt-0.5 leading-relaxed">
            {privacyDisclosure} Generated emails are never sent automatically — you must review and
            confirm sending inside Compose Email.
          </p>
        </div>
      </div>

      {combinedError && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-3 text-xs text-[var(--color-error-text)]"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            <p>{combinedError}</p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              clearAiError();
              clearSpeechError();
            }}
          >
            Dismiss
          </Button>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle as="h2">1. Record or Enter Transcript</CardTitle>
          <CardDescription>
            Choose your spoken language, record via Web Speech API (or upload an audio file when
            server transcription is enabled), and edit the transcript before drafting.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <MicrophonePermission supported={supported} permissionState={permissionState} />

          <div className="max-w-md">
            <SpeechLanguageSelector
              languages={languages}
              value={languageCode}
              onChange={setLanguageCode}
              disabled={isRecording}
            />
          </div>

          <VoiceRecorder
            supported={supported}
            status={status}
            isRecording={isRecording}
            isPaused={isPaused}
            elapsedSeconds={elapsedSeconds}
            serverTranscription={serverTranscription}
            transcribingAudio={transcribingAudio}
            onStart={() => startRecording({ resume: false })}
            onPause={pauseRecording}
            onResume={resumeRecording}
            onStop={stopRecording}
            onRetry={handleRetryRecording}
            onUploadAudio={handleUploadAudio}
          />

          <TranscriptionEditor
            transcript={transcript}
            interimTranscript={interimTranscript}
            isRtl={isRtl}
            onChange={setTranscript}
            onClear={handleClearTranscript}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle as="h2">2. Email Formatting &amp; Generation</CardTitle>
          <CardDescription>
            Configure purpose, tone, formality, and length. Only the facts in your transcript are
            used; missing dates, names, or attachments stay blank for you to verify.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <VoiceEmailOptions options={options} onChange={setOptions} />

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border)] pt-3">
            <p className="text-xs text-[var(--color-text-muted)]">
              Drafts open in the existing Compose editor for final review — never sent automatically.
            </p>
            <Button
              type="button"
              variant="primary"
              loading={generating}
              disabled={isRecording || transcribingAudio}
              leftIcon={<Sparkles className="h-4 w-4" strokeWidth={1.75} />}
              onClick={handleGenerate}
            >
              Generate Email Draft
            </Button>
          </div>
        </CardContent>
      </Card>

      <VoiceEmailPreview draft={generatedDraft} isRtl={isRtl} />
    </div>
  );
}
