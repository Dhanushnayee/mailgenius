import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Phase 10 REST API service for Gemini-powered AI Email Generation & Personalization.
 * All Gemini execution occurs strictly server-side behind /api/v1/ai/email/*.
 */
export const aiEmailService = {
  async generateEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const headers = {};
    if (idempotencyKey) {
      headers['Idempotency-Key'] = idempotencyKey;
    }
    const response = await apiClient.post('/ai/email/generate/', payload, {
      headers,
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async regenerateEmail(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const headers = {};
    if (idempotencyKey) {
      headers['Idempotency-Key'] = idempotencyKey;
    }
    const response = await apiClient.post('/ai/email/regenerate/', payload, {
      headers,
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async listGenerationHistory({
    category = '',
    categoryGroup = '',
    page = 1,
    pageSize = 10,
    signal,
  } = {}) {
    const params = {
      page,
      page_size: pageSize,
    };
    if (category) params.category = category;
    if (categoryGroup) params.category_group = categoryGroup;

    const response = await apiClient.get('/ai/email/generation-history/', {
      params,
      signal,
    });
    return response.data;
  },

  async getGenerationHistoryDetail(recordId, { signal } = {}) {
    const response = await apiClient.get(`/ai/email/generation-history/${recordId}/`, {
      signal,
    });
    return response.data;
  },
};

export default aiEmailService;
