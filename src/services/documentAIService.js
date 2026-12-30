import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * REST API client for Phase 17 Module B: Document Intelligence (/api/v1/documents/*).
 */
export const documentAIService = {
  async listDocuments({ page = 1, pageSize = 20, documentType = '', status = '', signal } = {}) {
    const params = { page, page_size: pageSize };
    if (documentType && documentType !== 'all') params.document_type = documentType;
    if (status && status !== 'all') params.status = status;
    const response = await apiClient.get('/documents/', { params, signal });
    return response.data;
  },

  async searchDocuments({
    q = '',
    documentType = '',
    status = '',
    dateFrom = '',
    dateTo = '',
    page = 1,
    pageSize = 20,
    signal,
  } = {}) {
    const params = { page, page_size: pageSize };
    if (q && q.trim()) params.q = q.trim();
    if (documentType && documentType !== 'all') params.document_type = documentType;
    if (status && status !== 'all') params.status = status;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const response = await apiClient.get('/documents/search/', { params, signal });
    return response.data;
  },

  async uploadDocument({ file, title = '', retentionDays = null, onUploadProgress } = {}) {
    await ensureCsrfToken();
    const formData = new FormData();
    formData.append('file', file);
    if (title && title.trim()) formData.append('title', title.trim());
    if (retentionDays) formData.append('retention_days', String(retentionDays));
    const response = await apiClient.post('/documents/upload/', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    });
    return response.data;
  },

  async getDocument(documentId, { signal } = {}) {
    const response = await apiClient.get(`/documents/${encodeURIComponent(documentId)}/`, { signal });
    return response.data;
  },

  async getDocumentStatus(documentId) {
    const response = await apiClient.get(`/documents/${encodeURIComponent(documentId)}/status/`);
    return response.data;
  },

  async updateDocument(documentId, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/documents/${encodeURIComponent(documentId)}/`, payload);
    return response.data;
  },

  async deleteDocument(documentId) {
    await ensureCsrfToken();
    const response = await apiClient.delete(`/documents/${encodeURIComponent(documentId)}/`);
    return response.data;
  },

  async summarizeDocument(documentId, { style = 'short', forceRefresh = false } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/documents/${encodeURIComponent(documentId)}/summarize/`, {
      style,
      force_refresh: forceRefresh,
    });
    return response.data;
  },

  async askQuestion(documentId, { question }) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/documents/${encodeURIComponent(documentId)}/ask/`, {
      question,
    });
    return response.data;
  },

  async extractStructured(documentId, { customFields = [], forceRefresh = false } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/documents/${encodeURIComponent(documentId)}/extract/`, {
      custom_fields: customFields,
      force_refresh: forceRefresh,
    });
    return response.data;
  },

  async compareDocuments({ documentAId, documentBId, forceRefresh = false }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/documents/compare/', {
      document_a_id: documentAId,
      document_b_id: documentBId,
      force_refresh: forceRefresh,
    });
    return response.data;
  },
};

export default documentAIService;
