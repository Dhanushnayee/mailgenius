import apiClient, { ensureCsrfToken } from '@/services/apiClient';
import { getApiBaseUrl, resolveBackendUrl } from '@/utils/env';

/**
 * REST API service for Phase 08 Email Workspace & Local Draft Management.
 * Communicates with /api/v1/emails/* using HttpOnly JWT cookies + CSRF protection.
 */
export const emailService = {
  async listDrafts({
    q = '',
    status = '',
    isStarred = '',
    hasAttachments = '',
    ordering = 'updated_desc',
    page = 1,
    pageSize = 20,
    signal,
  } = {}) {
    const params = {
      ordering,
      page,
      page_size: pageSize,
    };
    if (q && q.trim()) params.q = q.trim();
    if (status && status !== 'all') params.status = status;
    if (isStarred === true || isStarred === 'true') params.is_starred = 'true';
    if (hasAttachments === true || hasAttachments === 'true') params.has_attachments = 'true';

    const response = await apiClient.get('/emails/drafts/', { params, signal });
    return response.data;
  },

  async searchDrafts(params = {}) {
    const response = await apiClient.get('/emails/search/', { params });
    return response.data;
  },

  async getDraft(draftId, { signal } = {}) {
    const response = await apiClient.get(`/emails/drafts/${encodeURIComponent(draftId)}/`, {
      signal,
    });
    return response.data;
  },

  async createDraft(payload) {
    await ensureCsrfToken();
    const response = await apiClient.post('/emails/drafts/', payload);
    return response.data;
  },

  async updateDraft(draftId, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(
      `/emails/drafts/${encodeURIComponent(draftId)}/`,
      payload,
    );
    return response.data;
  },

  async deleteDraft(draftId) {
    await ensureCsrfToken();
    const response = await apiClient.delete(`/emails/drafts/${encodeURIComponent(draftId)}/`);
    return response.data;
  },

  async uploadAttachment(draftId, file, { onUploadProgress, signal } = {}) {
    await ensureCsrfToken();
    const formData = new FormData();
    formData.append('file', file);

    const response = await apiClient.post(
      `/emails/drafts/${encodeURIComponent(draftId)}/attachments/`,
      formData,
      {
        headers: {
          'Content-Type': undefined,
        },
        timeout: 60000,
        signal,
        onUploadProgress: (progressEvent) => {
          if (typeof onUploadProgress === 'function') {
            const total = progressEvent.total || file.size || 1;
            const percent = Math.min(100, Math.round((progressEvent.loaded * 100) / total));
            onUploadProgress(percent);
          }
        },
      },
    );
    return response.data;
  },

  async deleteAttachment(attachmentId) {
    await ensureCsrfToken();
    const response = await apiClient.delete(
      `/emails/attachments/${encodeURIComponent(attachmentId)}/`,
    );
    return response.data;
  },

  getAttachmentDownloadUrl(attachmentId, rawDownloadUrl = '') {
    if (rawDownloadUrl && typeof rawDownloadUrl === 'string' && rawDownloadUrl.trim()) {
      return resolveBackendUrl(rawDownloadUrl);
    }
    return `${getApiBaseUrl()}/emails/attachments/${encodeURIComponent(attachmentId)}/download/`;
  },
};

export default emailService;
