import apiClient, { ensureCsrfToken } from '@/services/apiClient';

function buildHeaders(idempotencyKey) {
  return idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {};
}

/**
 * Phase 12 REST API service for Gemini-powered Smart Reply generation.
 */
export const aiSmartReplyService = {
  async generateReplies(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/smart-reply/generate/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async listHistory({ page = 1, pageSize = 10, signal } = {}) {
    const response = await apiClient.get('/ai/phase12/history/', {
      params: { operation: 'smart_reply', page, page_size: pageSize },
      signal,
    });
    return response.data;
  },
};

export default aiSmartReplyService;
