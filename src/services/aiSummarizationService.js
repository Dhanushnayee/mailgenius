import apiClient, { ensureCsrfToken } from '@/services/apiClient';

function buildHeaders(idempotencyKey) {
  return idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {};
}

/**
 * Phase 12 REST API service for Gemini-powered Email Summarization.
 */
export const aiSummarizationService = {
  async summarizeEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/summarize/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async listHistory({ page = 1, pageSize = 10, signal } = {}) {
    const response = await apiClient.get('/ai/phase12/history/', {
      params: { operation: 'email_summarize', page, page_size: pageSize },
      signal,
    });
    return response.data;
  },
};

export default aiSummarizationService;
