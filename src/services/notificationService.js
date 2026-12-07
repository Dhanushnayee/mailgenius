import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Centralized Notification API service for /api/v1/notifications/*.
 * Backed by deduplicated WorkspaceNotification records (Phase 18+).
 */
export const notificationService = {
  async getNotifications({ category, status, dateFrom, dateTo, page, limit } = {}) {
    const params = {};
    if (category && category !== 'all') params.category = category;
    if (status && status !== 'all') params.status = status;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (page) params.page = page;
    if (limit) params.limit = limit;
    const response = await apiClient.get('/notifications/', {
      params: Object.keys(params).length > 0 ? params : undefined,
    });
    return response.data;
  },

  async getUnreadCount() {
    const response = await apiClient.get('/notifications/unread-count/');
    return response.data;
  },

  async markAsRead(notificationId) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/notifications/${notificationId}/read/`, {});
    return response.data;
  },

  async markAsUnread(notificationId) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/notifications/${notificationId}/unread/`, {});
    return response.data;
  },

  async archive(notificationId) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/notifications/${notificationId}/archive/`, {});
    return response.data;
  },

  async deleteNotification(notificationId) {
    await ensureCsrfToken();
    const response = await apiClient.delete(`/notifications/${notificationId}/`);
    return response.data;
  },

  async markAllAsRead() {
    await ensureCsrfToken();
    const response = await apiClient.post('/notifications/read-all/', {});
    return response.data;
  },

  async getPreferences() {
    const response = await apiClient.get('/notifications/preferences/');
    return response.data;
  },

  async updatePreferences(payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch('/notifications/preferences/', payload);
    return response.data;
  },
};

export default notificationService;
