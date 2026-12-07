import apiClient, { normalizeApiError } from './apiClient';

/**
 * Phase 13 Advanced Server-Side Email & Template Search API service.
 * Communicates strictly with /api/v1/email/search/ endpoints.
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

export async function searchEmailsAndTemplates(params = {}, config = {}) {
  try {
    const cleanParams = {};
    for (const [key, val] of Object.entries(params)) {
      if (val !== undefined && val !== null && val !== '') {
        cleanParams[key] = val;
      }
    }
    const { data } = await apiClient.get('/email/search/', {
      params: cleanParams,
      ...config,
    });
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to execute email search.');
  }
}

export async function getSearchSuggestions(q = '', config = {}) {
  try {
    const { data } = await apiClient.get('/email/search/suggestions/', {
      params: q ? { q } : undefined,
      ...config,
    });
    return data.data?.suggestions || [];
  } catch (err) {
    throw toServiceError(err, 'Unable to load search suggestions.');
  }
}
