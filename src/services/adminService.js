import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Phase 19 Admin Dashboard API service (/api/v1/admin/*).
 * Every endpoint is independently enforced with server-side IsPlatformAdmin RBAC.
 */
export const adminService = {
  async getDashboard({ preset = '30d', dateFrom, dateTo } = {}) {
    const params = { preset };
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const response = await apiClient.get('/admin/dashboard/', { params });
    return response.data;
  },

  async getUsers({ search = '', role = '', status = '', verified = '', plan = '', page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (search) params.search = search;
    if (role) params.role = role;
    if (status) params.status = status;
    if (verified !== '') params.verified = verified;
    if (plan) params.plan = plan;
    const response = await apiClient.get('/admin/users/', { params });
    return response.data;
  },

  async getUserDetail(userId) {
    const response = await apiClient.get(`/admin/users/${userId}/`);
    return response.data;
  },

  async suspendUser(userId, { reason = '', confirmed = true } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/admin/users/${userId}/suspend/`, {
      reason,
      confirmed: Boolean(confirmed),
    });
    return response.data;
  },

  async reactivateUser(userId, { reason = '' } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/admin/users/${userId}/reactivate/`, {
      reason,
    });
    return response.data;
  },

  async changeUserRole(userId, { role, reason = '', confirmed = true } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/admin/users/${userId}/role/`, {
      role,
      reason,
      confirmed: Boolean(confirmed),
    });
    return response.data;
  },

  async getSubscriptions({ status = '', plan = '', page = 1, pageSize = 25 } = {}) {
    const params = { page, page_size: pageSize };
    if (status) params.status = status;
    if (plan) params.plan = plan;
    const response = await apiClient.get('/admin/subscriptions/', { params });
    return response.data;
  },

  async getPlans() {
    const response = await apiClient.get('/admin/plans/');
    return response.data;
  },

  async createPlan(payload) {
    await ensureCsrfToken();
    const response = await apiClient.post('/admin/plans/', payload);
    return response.data;
  },

  async updatePlan(planId, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/admin/plans/${planId}/`, payload);
    return response.data;
  },

  async getUsage({ preset = '30d', dateFrom, dateTo } = {}) {
    const params = { preset };
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const response = await apiClient.get('/admin/usage/', { params });
    return response.data;
  },

  async getAuditLogs({ search = '', action = '', actor = '', dateFrom = '', dateTo = '', page = 1, pageSize = 30 } = {}) {
    const params = { page, page_size: pageSize };
    if (search) params.search = search;
    if (action) params.action = action;
    if (actor) params.actor = actor;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const response = await apiClient.get('/admin/audit-logs/', { params });
    return response.data;
  },

  async getSystemHealth() {
    const response = await apiClient.get('/admin/system-health/');
    return response.data;
  },
};

export default adminService;
