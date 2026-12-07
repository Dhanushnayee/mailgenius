import apiClient, { ensureCsrfToken } from '@/services/apiClient';
import { getApiBaseUrl } from '@/utils/env';

/**
 * Resolve a backend relative avatar URL (e.g. /api/v1/profile/avatar/?v=123)
 * against the configured API origin so browser <img> requests carry cookies safely.
 */
export function resolveAvatarUrl(avatarPath) {
  if (!avatarPath || typeof avatarPath !== 'string') {
    return '';
  }
  if (avatarPath.startsWith('blob:')) {
    return avatarPath;
  }
  if (avatarPath.startsWith('https://') || avatarPath.startsWith('http://')) {
    return avatarPath;
  }
  const base = getApiBaseUrl();
  try {
    const parsed = new URL(base);
    return `${parsed.origin}${avatarPath.startsWith('/') ? avatarPath : `/${avatarPath}`}`;
  } catch {
    return avatarPath;
  }
}

/**
 * Phase 06 API service wrappers for user profiles, private avatars, onboarding,
 * preferences, password change, verified email change, data export, and account deletion.
 */
export const profileService = {
  async getProfile() {
    const response = await apiClient.get('/profile/');
    return response.data;
  },

  async updateProfile(payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch('/profile/', payload);
    return response.data;
  },

  async uploadAvatar(file) {
    await ensureCsrfToken();
    const formData = new FormData();
    formData.append('avatar', file);
    const response = await apiClient.post('/profile/avatar/', formData, {
      headers: {
        'Content-Type': undefined,
      },
    });
    return response.data;
  },

  async removeAvatar() {
    await ensureCsrfToken();
    const response = await apiClient.delete('/profile/avatar/');
    return response.data;
  },

  async getOnboarding() {
    const response = await apiClient.get('/onboarding/');
    return response.data;
  },

  async saveOnboardingProgress(payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch('/onboarding/', payload);
    return response.data;
  },

  async completeOnboarding(payload = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post('/onboarding/complete/', payload);
    return response.data;
  },

  async getPreferences() {
    const response = await apiClient.get('/preferences/');
    return response.data;
  },

  async updatePreferences(payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch('/preferences/', payload);
    return response.data;
  },

  async changePassword({ currentPassword, newPassword, confirmPassword, keepCurrentSession = true }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/auth/change-password/', {
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
      keep_current_session: Boolean(keepCurrentSession),
    });
    return response.data;
  },

  async requestEmailChange({ currentPassword, newEmail }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/account/email-change/request/', {
      current_password: currentPassword,
      new_email: newEmail,
    });
    return response.data;
  },

  async confirmEmailChange({ otp }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/account/email-change/confirm/', {
      otp,
    });
    return response.data;
  },

  async getAccountExport() {
    const response = await apiClient.get('/account/export/');
    return response.data;
  },

  async downloadAccountExport() {
    const response = await apiClient.get('/account/export/', {
      params: { download: '1' },
      responseType: 'blob',
    });
    const disposition = response.headers?.['content-disposition'] || '';
    const filenameMatch = disposition.match(/filename="?([^";]+)"?/i);
    const filename = filenameMatch?.[1] || 'mailgenius-account-export.json';

    const blob =
      response.data instanceof Blob
        ? response.data
        : new Blob([JSON.stringify(response.data, null, 2)], {
            type: 'application/json;charset=utf-8',
          });

    const objectUrl = window.URL.createObjectURL(blob);
    try {
      const anchor = document.createElement('a');
      anchor.href = objectUrl;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    } finally {
      window.URL.revokeObjectURL(objectUrl);
    }
    return { filename };
  },

  async requestAccountDeletion({ currentPassword, reason = '' }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/account/delete/request/', {
      current_password: currentPassword,
      reason,
    });
    return response.data;
  },

  async confirmAccountDeletion({ currentPassword, confirmationToken, confirmationPhrase }) {
    await ensureCsrfToken();
    const response = await apiClient.post('/account/delete/confirm/', {
      current_password: currentPassword,
      confirmation_token: confirmationToken,
      confirmation_phrase: confirmationPhrase,
    });
    return response.data;
  },
};
