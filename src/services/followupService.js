import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Centralized Phase 18 API client for /api/v1/follow-ups/*.
 */
export const followupService = {
  async list({ section, status, priority, search, limit } = {}) {
    const params = {};
    if (section && section !== 'all') params.section = section;
    if (status && status !== 'all') params.status = status;
    if (priority && priority !== 'all') params.priority = priority;
    if (search && search.trim()) params.search = search.trim();
    if (limit) params.limit = limit;
    const response = await apiClient.get('/follow-ups/', { params });
    return response.data?.data ?? response.data;
  },

  async getById(id) {
    const response = await apiClient.get(`/follow-ups/${id}/`);
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async create(payload) {
    await ensureCsrfToken();
    const response = await apiClient.post('/follow-ups/', payload);
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async update(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/follow-ups/${id}/`, payload);
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async complete(id) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/follow-ups/${id}/complete/`, {});
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async snooze(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/follow-ups/${id}/snooze/`, payload);
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async cancel(id) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/follow-ups/${id}/cancel/`, {});
    return response.data?.data?.followup ?? response.data?.data ?? response.data;
  },

  async generateDraft(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/follow-ups/${id}/generate-draft/`, payload);
    return response.data?.data ?? response.data;
  },
};

export default followupService;
