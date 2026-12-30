import apiClient, { ensureCsrfToken } from '@/services/apiClient';

function buildHeaders(idempotencyKey) {
  const headers = {};
  if (idempotencyKey) {
    headers['Idempotency-Key'] = idempotencyKey;
  }
  return headers;
}

/**
 * Phase 11 REST API service for Gemini-powered Email Writing Improvement Toolkit.
 * All Gemini execution occurs strictly server-side behind /api/v1/ai/writing/*.
 */
export const aiWritingService = {
  async rewriteEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/rewrite/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async correctGrammar(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/grammar/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async adjustTone(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/tone/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async shortenEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/shorten/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async expandEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/expand/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async improveWriting(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/writing/improve/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async listHistory({ operation = '', page = 1, pageSize = 10, signal } = {}) {
    const params = {
      page,
      page_size: pageSize,
    };
    if (operation) params.operation = operation;
    const response = await apiClient.get('/ai/writing/history/', {
      params,
      signal,
    });
    return response.data;
  },

  async getHistoryDetail(recordId, { signal } = {}) {
    const response = await apiClient.get(`/ai/writing/history/${recordId}/`, {
      signal,
    });
    return response.data;
  },
};

export default aiWritingService;
