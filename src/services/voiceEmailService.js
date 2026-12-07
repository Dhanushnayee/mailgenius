import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * REST API client for Phase 17 Module C: Voice-to-Email (/api/v1/voice/*).
 */
export const voiceEmailService = {
  async getLanguages({ signal } = {}) {
    const response = await apiClient.get('/voice/languages/', { signal });
    return response.data;
  },

  async transcribeAudio({ audioFile, languageCode = 'en-US', durationSeconds = null }) {
    await ensureCsrfToken();
    const formData = new FormData();
    formData.append('audio', audioFile);
    formData.append('language_code', languageCode);
    if (durationSeconds != null) {
      formData.append('duration_seconds', String(durationSeconds));
    }
    const response = await apiClient.post('/voice/transcribe/', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  async generateEmailFromTranscript({
    transcript,
    purpose = 'professional',
    tone = 'professional',
    formality = 'balanced',
    length = 'medium',
    languageCode = 'en-US',
    recipientContext = '',
    additionalInstructions = '',
    includeSubject = true,
  }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/voice/email/generate/', {
      transcript,
      purpose,
      tone,
      formality,
      length,
      language_code: languageCode,
      recipient_context: recipientContext,
      additional_instructions: additionalInstructions,
      include_subject: includeSubject,
    });
    return response.data;
  },
};

export default voiceEmailService;
