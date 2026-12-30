import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Centralized Phase 18 API client for /api/v1/scheduled-emails/*.
 */
export const scheduledEmailService = {
  async list({ status, search, dateFrom, dateTo, limit } = {}) {
    const params = {};
    if (status && status !== 'all') params.status = status;
    if (search && search.trim()) params.search = search.trim();
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (limit) params.limit = limit;
    const response = await apiClient.get('/scheduled-emails/', { params });
    return response.data?.data ?? response.data;
  },

  async listUpcoming({ limit = 20 } = {}) {
    const response = await apiClient.get('/scheduled-emails/upcoming/', { params: { limit } });
    return response.data?.data ?? response.data;
  },

  async getById(id) {
    const response = await apiClient.get(`/scheduled-emails/${id}/`);
    return response.data?.data?.scheduled_email ?? response.data?.data ?? response.data;
  },

  async create(payload) {
    await ensureCsrfToken();
    const response = await apiClient.post('/scheduled-emails/', payload);
    return response.data?.data?.scheduled_email ?? response.data?.data ?? response.data;
  },

  async update(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/scheduled-emails/${id}/`, payload);
    return response.data?.data?.scheduled_email ?? response.data?.data ?? response.data;
  },

  async reschedule(id, payload) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/scheduled-emails/${id}/reschedule/`, payload);
    return response.data?.data?.scheduled_email ?? response.data?.data ?? response.data;
  },

  async cancel(id, reason = '') {
    await ensureCsrfToken();
    const response = await apiClient.post(`/scheduled-emails/${id}/cancel/`, { reason });
    return response.data?.data?.scheduled_email ?? response.data?.data ?? response.data;
  },

  async getHistory(id) {
    const response = await apiClient.get(`/scheduled-emails/${id}/history/`);
    return response.data?.data ?? response.data;
  },

  async reconcile(id) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/scheduled-emails/${id}/reconcile/`, {});
    return response.data?.data ?? response.data;
  },
};

export default scheduledEmailService;
