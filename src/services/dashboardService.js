import apiClient from '@/services/apiClient';

/**
 * Centralized Phase 07 Dashboard API service.
 * Reuses the shared Axios instance with HttpOnly JWT cookies and single-flight refresh.
 */
export const dashboardService = {
  async getOverview() {
    const response = await apiClient.get('/dashboard/overview/');
    return response.data;
  },

  async getActivity({ category = 'all', limit = 10 } = {}) {
    const response = await apiClient.get('/dashboard/activity/', {
      params: { category, limit },
    });
    return response.data;
  },

  async getProductivity() {
    const response = await apiClient.get('/dashboard/productivity/');
    return response.data;
  },

  async getGettingStarted() {
    const response = await apiClient.get('/dashboard/getting-started/');
    return response.data;
  },
};

export default dashboardService;
