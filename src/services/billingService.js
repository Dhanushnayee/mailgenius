import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * Phase 19 Subscription & Billing API service (/api/v1/plans/*, /subscriptions/*, /billing/*).
 * Paid activation occurs strictly via verified payment provider webhooks on the backend.
 */
export const billingService = {
  async getPlans() {
    const response = await apiClient.get('/plans/');
    return response.data;
  },

  async getCurrentSubscription() {
    const response = await apiClient.get('/subscriptions/current/');
    return response.data;
  },

  async initiateCheckout({ planCode, successUrl, cancelUrl, idempotencyKey } = {}) {
    await ensureCsrfToken();
    const payload = { plan_code: planCode };
    if (successUrl) payload.success_url = successUrl;
    if (cancelUrl) payload.cancel_url = cancelUrl;
    if (idempotencyKey) payload.idempotency_key = idempotencyKey;
    const response = await apiClient.post('/subscriptions/checkout/', payload);
    return response.data;
  },

  async changePlan({ planCode } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/subscriptions/change-plan/', {
      plan_code: planCode,
    });
    return response.data;
  },

  async cancelSubscription({ atPeriodEnd = true, reason = '', confirmed = true } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/subscriptions/cancel/', {
      at_period_end: Boolean(atPeriodEnd),
      reason,
      confirmed: Boolean(confirmed),
    });
    return response.data;
  },

  async resumeSubscription() {
    await ensureCsrfToken();
    const response = await apiClient.post('/subscriptions/resume/', {});
    return response.data;
  },

  async getHistory() {
    const response = await apiClient.get('/subscriptions/history/');
    return response.data;
  },

  async getTransactions() {
    const response = await apiClient.get('/billing/transactions/');
    return response.data;
  },

  async getInvoices() {
    const response = await apiClient.get('/billing/invoices/');
    return response.data;
  },

  async getInvoiceDetail(invoiceId) {
    const response = await apiClient.get(`/billing/invoices/${invoiceId}/`);
    return response.data;
  },

  async downloadInvoiceReceipt(invoiceId) {
    const response = await apiClient.get(`/billing/invoices/${invoiceId}/`, {
      params: { download: '1' },
      responseType: 'text',
      headers: { Accept: 'text/plain, application/json' },
    });
    const disposition = response.headers?.['content-disposition'] || '';
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    const filename = match?.[1] || `invoice-${invoiceId}.txt`;
    return {
      text: typeof response.data === 'string' ? response.data : '',
      filename,
    };
  },
};

export default billingService;
