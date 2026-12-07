import apiClient from '@/services/apiClient';

function buildDateParams({ preset, dateFrom, dateTo, timezone } = {}) {
  const params = {};
  if (preset) params.preset = preset;
  if (dateFrom) params.date_from = dateFrom;
  if (dateTo) params.date_to = dateTo;
  if (timezone) params.timezone = timezone;
  return params;
}

/**
 * Phase 19 User Analytics API service (/api/v1/analytics/*).
 * All metrics are computed server-side from real PostgreSQL records.
 */
export const analyticsService = {
  async getOverview(options = {}) {
    const response = await apiClient.get('/analytics/overview/', {
      params: buildDateParams(options),
    });
    return response.data;
  },

  async getEmailAnalytics(options = {}) {
    const response = await apiClient.get('/analytics/email/', {
      params: buildDateParams(options),
    });
    return response.data;
  },

  async getAiUsageAnalytics(options = {}) {
    const response = await apiClient.get('/analytics/ai-usage/', {
      params: buildDateParams(options),
    });
    return response.data;
  },

  async getProductivityAnalytics(options = {}) {
    const response = await apiClient.get('/analytics/productivity/', {
      params: buildDateParams(options),
    });
    return response.data;
  },

  async getAutomationAnalytics(options = {}) {
    const response = await apiClient.get('/analytics/automation/', {
      params: buildDateParams(options),
    });
    return response.data;
  },

  async exportCsv(options = {}) {
    const response = await apiClient.get('/analytics/export/', {
      params: buildDateParams(options),
      responseType: 'text',
      headers: { Accept: 'text/csv, application/json' },
    });
    const disposition = response.headers?.['content-disposition'] || '';
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    const filename = match?.[1] || 'mailgenius-analytics.csv';
    return {
      csv: typeof response.data === 'string' ? response.data : '',
      filename,
    };
  },
};

export default analyticsService;
