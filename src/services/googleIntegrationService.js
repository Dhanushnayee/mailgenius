import apiClient, { ensureCsrfToken, normalizeApiError } from './apiClient';
import { isTrustedGoogleAuthorizationUrl } from '@/constants/googleIntegration';

/**
 * Phase 14 Google OAuth 2.0 & Connected Account REST API service.
 * Communicates strictly with backend /api/v1/integrations/google/* endpoints.
 * Never handles or stores Google client secrets, access tokens, or refresh tokens.
 */

function toServiceError(err, fallbackMessage) {
  if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') {
    return err;
  }
  const normalized = normalizeApiError(err);
  return {
    ...normalized,
    message: normalized?.message || fallbackMessage,
  };
}

export const googleIntegrationService = {
  async getStatus({ signal } = {}) {
    try {
      const response = await apiClient.get('/integrations/google/status/', { signal });
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to load Google connection status.');
    }
  },

  async getAccount({ signal } = {}) {
    try {
      const response = await apiClient.get('/integrations/google/account/', { signal });
      return response.data?.data?.account || null;
    } catch (err) {
      throw toServiceError(err, 'Unable to load connected Google account details.');
    }
  },

  async initiateConnect({ mode = 'connect', returnTarget = 'settings', draftId = null } = {}) {
    try {
      await ensureCsrfToken();
      const body = {
        mode,
        return_target: returnTarget,
      };
      if (draftId) {
        body.draft_id = draftId;
      }
      const response = await apiClient.post('/integrations/google/connect/', body);
      const data = response.data?.data;
      if (!data?.authorization_url || !isTrustedGoogleAuthorizationUrl(data.authorization_url)) {
        throw {
          status: 502,
          code: 'invalid_authorization_url',
          message: 'Received an invalid Google authorization URL from the server.',
        };
      }
      return data;
    } catch (err) {
      throw toServiceError(err, 'Unable to start Google authorization. Please try again.');
    }
  },

  async verifyConnection() {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/integrations/google/verify/', {});
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to verify Google account connection.');
    }
  },

  async disconnectAccount() {
    try {
      await ensureCsrfToken();
      const response = await apiClient.post('/integrations/google/disconnect/', {});
      return response.data?.data;
    } catch (err) {
      throw toServiceError(err, 'Unable to disconnect Google account.');
    }
  },
};

export default googleIntegrationService;
