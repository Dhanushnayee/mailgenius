import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * REST API service for Phase 09 Gemini AI Engine foundation.
 * All Gemini communication executes strictly server-side behind /api/v1/ai/*.
 */
export const aiService = {
  async getStatus({ signal } = {}) {
    const response = await apiClient.get('/ai/status/', { signal });
    return response.data;
  },

  async testConnection({ signal } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/ai/test-connection/', null, {
      timeout: 45000,
      signal,
    });
    return response.data;
  },

  async getUsage({ feature = '', model = '', dateFrom = '', dateTo = '', page = 1, pageSize = 20, signal } = {}) {
    const params = {
      page,
      page_size: pageSize,
    };
    if (feature) params.feature = feature;
    if (model) params.model = model;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;

    const response = await apiClient.get('/ai/usage/', { params, signal });
    return response.data;
  },

  async getUsageSummary({ signal } = {}) {
    const response = await apiClient.get('/ai/usage/summary/', { signal });
    return response.data;
  },

  async getRequests({ feature = '', status = '', page = 1, pageSize = 10, signal } = {}) {
    const params = {
      page,
      page_size: pageSize,
    };
    if (feature) params.feature = feature;
    if (status) params.status = status;

    const response = await apiClient.get('/ai/requests/', { params, signal });
    return response.data;
  },

  async getAdminConfig({ signal } = {}) {
    const response = await apiClient.get('/ai/admin/config/', { signal });
    return response.data;
  },
};

export default aiService;
