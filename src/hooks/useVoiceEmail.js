import { useCallback, useEffect, useState } from 'react';
import { DEFAULT_VOICE_LANGUAGES, VOICE_PRIVACY_DISCLOSURE } from '@/constants/phase17';
import { voiceEmailService } from '@/services/voiceEmailService';

export function useVoiceEmail() {
  const [languages, setLanguages] = useState(DEFAULT_VOICE_LANGUAGES);
  const [serverTranscription, setServerTranscription] = useState({
    enabled: false,
    configured: false,
    model: 'gemini-3.5-transcribe',
    max_audio_mb: 10,
    max_duration_seconds: 300,
    persists_audio: false,
  });
  const [privacyDisclosure, setPrivacyDisclosure] = useState(VOICE_PRIVACY_DISCLOSURE);
  const [loadingCapabilities, setLoadingCapabilities] = useState(true);

  const [generating, setGenerating] = useState(false);
  const [transcribingAudio, setTranscribingAudio] = useState(false);
  const [error, setError] = useState('');
  const [generatedDraft, setGeneratedDraft] = useState(null);

  useEffect(() => {
    let active = true;
    setLoadingCapabilities(true);
    voiceEmailService
      .getLanguages()
      .then((res) => {
        if (!active) return;
        const data = res?.data;
        if (Array.isArray(data?.languages) && data.languages.length > 0) {
          setLanguages(data.languages);
        }
        if (data?.server_transcription) {
          setServerTranscription(data.server_transcription);
        }
        if (data?.privacy_disclosure) {
          setPrivacyDisclosure(data.privacy_disclosure);
        }
      })
      .catch(() => {
        // Fall back safely to default catalog when backend is temporarily unavailable
      })
      .finally(() => {
        if (active) setLoadingCapabilities(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const transcribeUploadedAudio = useCallback(async ({ audioFile, languageCode }) => {
    setTranscribingAudio(true);
    setError('');
    try {
      const res = await voiceEmailService.transcribeAudio({ audioFile, languageCode });
      return res?.data;
    } catch (err) {
      setError(err?.message || 'Server-side audio transcription failed.');
      throw err;
    } finally {
      setTranscribingAudio(false);
    }
  }, []);

  const generateDraft = useCallback(async (options) => {
    const cleaned = (options?.transcript || '').trim();
    if (cleaned.length < 5) {
      const msg = 'Record, paste, or type at least 5 characters before generating an email draft.';
      setError(msg);
      return null;
    }
    setGenerating(true);
    setError('');
    try {
      const res = await voiceEmailService.generateEmailFromTranscript({
        ...options,
        transcript: cleaned,
      });
      const draft = res?.data?.draft || null;
      setGeneratedDraft(draft);
      return draft;
    } catch (err) {
      setError(err?.message || 'Could not generate an email draft from the transcript.');
      throw err;
    } finally {
      setGenerating(false);
    }
  }, []);

  return {
    languages,
    serverTranscription,
    privacyDisclosure,
    loadingCapabilities,
    generating,
    transcribingAudio,
    error,
    generatedDraft,
    clearError: () => setError(''),
    clearDraft: () => setGeneratedDraft(null),
    transcribeUploadedAudio,
    generateDraft,
  };
}
