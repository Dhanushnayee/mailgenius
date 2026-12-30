import apiClient, { ensureCsrfToken } from '@/services/apiClient';

function buildHeaders(idempotencyKey) {
  return idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {};
}

/**
 * Phase 12 REST API service for Gemini-powered AI Subject Generation.
 */
export const aiSubjectService = {
  async generateSubjects(payload, { idempotencyKey = '', signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/subject/generate/', payload, {
      headers: buildHeaders(idempotencyKey),
      timeout: 60000,
      signal,
    });
    return response.data;
  },

  async listHistory({ page = 1, pageSize = 10, signal } = {}) {
    const response = await apiClient.get('/ai/phase12/history/', {
      params: { operation: 'subject_generation', page, page_size: pageSize },
      signal,
    });
    return response.data;
  },
};

export default aiSubjectService;
