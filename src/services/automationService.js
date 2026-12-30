import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Centralized Phase 18 API client for /api/v1/automations/*.
 */
export const automationService = {
  async list({ status, search } = {}) {
    const params = {};
    if (status && status !== 'all') params.status = status;
    if (search && search.trim()) params.search = search.trim();
    const response = await apiClient.get('/automations/', { params });
    return response.data?.data ?? response.data;
  },

  async getTemplates() {
    const response = await apiClient.get('/automations/templates/');
    return response.data?.data ?? response.data;
  },

  async getById(id) {
    const response = await apiClient.get(`/automations/${id}/`);
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async create(payload) {
    await ensureCsrfToken();
    const response = await apiClient.post('/automations/', payload);
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async update(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/automations/${id}/`, payload);
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async remove(id) {
    await ensureCsrfToken();
    const response = await apiClient.delete(`/automations/${id}/`);
    return response.data?.data ?? response.data;
  },

  async pause(id) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/automations/${id}/pause/`, {});
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async resume(id) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/automations/${id}/resume/`, {});
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async approveSend(id, { confirmed = true, sender_connection_id = null } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/automations/${id}/approve-send/`, {
      confirmed,
      sender_connection_id,
    });
    return response.data?.data?.automation ?? response.data?.data ?? response.data;
  },

  async runManually(id, { event_context = {}, idempotency_key = '' } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/automations/${id}/run/`, {
      event_context,
      idempotency_key,
    });
    return response.data?.data?.execution ?? response.data?.data ?? response.data;
  },

  async getExecutions(id, { limit = 50 } = {}) {
    const response = await apiClient.get(`/automations/${id}/executions/`, { params: { limit } });
    return response.data?.data ?? response.data;
  },
};

export default automationService;
