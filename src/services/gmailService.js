import apiClient, { ensureCsrfToken, normalizeApiError } from './apiClient';

/**
 * Phase 15 Read-Only Gmail Inbox, Threads, Labels, Drafts & Synchronization API service.
 * Communicates strictly with backend /api/v1/gmail/* endpoints.
 * Never handles OAuth credentials or performs write/send operations against Gmail.
 */

function toServiceError(err, fallbackMessage) {
  if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') {
    return err;
  }
  const normalized = normalizeApiError(err);
  return {
    ...normalized,
    code: normalized?.errors?.code || normalized?.code || 'gmail_request_error',
    message: normalized?.message || fallbackMessage,
  };
}

function cleanParams(params = {}) {
  const out = {};
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      out[key] = value;
    }
  });
  return out;
}

export const gmailService = {
  async getInbox(params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/inbox/', {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load synchronized Gmail messages.');
    }
  },

  async getMessage(messageId, { includeBody = true, signal } = {}) {
    try {
      const response = await apiClient.get(`/gmail/messages/${encodeURIComponent(messageId)}/`, {
        params: { include_body: includeBody ? 'true' : 'false' },
        signal,
      });
      return response.data?.data?.message || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail message details.');
    }
  },

  async getMessageBody(messageId, { signal } = {}) {
    try {
      const response = await apiClient.get(
        `/gmail/messages/${encodeURIComponent(messageId)}/body/`,
        { signal },
      );
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load message body content.');
    }
  },

  async getThreads(params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/threads/', {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail conversation threads.');
    }
  },

  async getThread(threadId, params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get(`/gmail/threads/${encodeURIComponent(threadId)}/`, {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data?.thread || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail conversation thread.');
    }
  },

  async getLabels({ signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/labels/', { signal });
      return response.data?.data?.items || [];
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail labels.');
    }
  },

  async getLabelMessages(labelId, params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get(
        `/gmail/labels/${encodeURIComponent(labelId)}/messages/`,
        {
          params: cleanParams(params),
          signal,
        },
      );
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load messages for this Gmail label.');
    }
  },

  async getDrafts(params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/drafts/', {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load synchronized Gmail drafts.');
    }
  },

  async getDraft(draftId, { signal } = {}) {
    try {
      const response = await apiClient.get(`/gmail/drafts/${encodeURIComponent(draftId)}/`, {
        signal,
      });
      return response.data?.data?.draft || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail draft details.');
    }
  },

  async getSyncStatus({ signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/sync/status/', { signal });
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail synchronization status.');
    }
  },

  async startSync(syncConfig = {}) {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/sync/start/', syncConfig);
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to start Gmail synchronization.');
    }
  },

  async refreshSync() {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/sync/refresh/', {});
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to refresh Gmail synchronization.');
    }
  },

  async pauseSync() {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/sync/pause/', {});
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to pause Gmail synchronization.');
    }
  },

  async resumeSync() {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/sync/resume/', {});
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to resume Gmail synchronization.');
    }
  },

  async getSyncHistory({ limit = 20, signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/sync/history/', {
        params: { limit },
        signal,
      });
      return response.data?.data?.items || [];
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail synchronization history.');
    }
  },

  async getProfile({ signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/profile/', { signal });
      return response.data?.data?.profile || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Gmail profile metadata.');
    }
  },

  // ---- Phase 16: Real Gmail Sending, Outgoing Attachments & Sent History ----

  async getSendReadiness({ signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/send/readiness/', { signal });
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to check Gmail sending readiness.');
    }
  },

  async previewSend(payload = {}) {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/send/preview/', payload);
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to validate email preview.');
    }
  },

  async sendEmail(payload = {}) {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/gmail/send/', payload);
      return {
        status: response.status,
        message: response.data?.message || '',
        data: response.data?.data || null,
        attempt: response.data?.data?.attempt || null,
        idempotentReplay: Boolean(response.data?.data?.idempotent_replay),
      };
    } catch (err) {
      throw toServiceError(err, 'Unable to send email through Gmail. Your draft is preserved.');
    }
  },

  async getSendStatus(attemptId, { signal } = {}) {
    try {
      const response = await apiClient.get(
        `/gmail/send/status/${encodeURIComponent(attemptId)}/`,
        { signal },
      );
      return response.data?.data?.attempt || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load email send status.');
    }
  },

  async reconcileSend(attemptId) {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post(
        `/gmail/send/reconcile/${encodeURIComponent(attemptId)}/`,
        {},
      );
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to reconcile send status right now.');
    }
  },

  async uploadOutgoingAttachment(file, { draftId = null, onUploadProgress } = {}) {
    try {
      await ensureCsrfToken();
      const formData = new FormData();
      formData.append('file', file);
      if (draftId) {
        formData.append('draft_id', draftId);
      }
      const response = await apiClient.post('/gmail/attachments/upload/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (evt) => {
          if (typeof onUploadProgress === 'function' && evt?.total) {
            onUploadProgress(Math.round((evt.loaded * 100) / evt.total));
          }
        },
      });
      return response.data?.data?.attachment || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to upload attachment.');
    }
  },

  async getOutgoingAttachment(attachmentId, { signal } = {}) {
    try {
      const response = await apiClient.get(
        `/gmail/attachments/${encodeURIComponent(attachmentId)}/`,
        { signal },
      );
      return response.data?.data?.attachment || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load attachment metadata.');
    }
  },

  async deleteOutgoingAttachment(attachmentId) {
    try {
      await ensureCsrfToken();
      const response = await apiClient.delete(
        `/gmail/attachments/${encodeURIComponent(attachmentId)}/`,
      );
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to remove attachment.');
    }
  },

  async listSentEmails(params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/sent/', {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load sent email history.');
    }
  },

  async searchSentEmails(params = {}, { signal } = {}) {
    try {
      const response = await apiClient.get('/gmail/sent/search/', {
        params: cleanParams(params),
        signal,
      });
      return response.data?.data || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to search sent email history.');
    }
  },

  async getSentEmailDetail(attemptId, { signal } = {}) {
    try {
      const response = await apiClient.get(`/gmail/sent/${encodeURIComponent(attemptId)}/`, {
        signal,
      });
      return response.data?.data?.attempt || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load sent email details.');
    }
  },
};

export default gmailService;
