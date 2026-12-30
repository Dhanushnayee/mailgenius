import apiClient, { ensureCsrfToken, normalizeApiError } from './apiClient';

/**
 * Phase 13 Email History Management REST API service.
 * Communicates strictly with /api/v1/email/history/ endpoints.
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

export async function listEmailHistory(params = {}, config = {}) {
  try {
    const { data } = await apiClient.get('/email/history/', { params, ...config });
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to load email history.');
  }
}

export async function getEmailHistoryItem(draftId, config = {}) {
  try {
    const { data } = await apiClient.get(
      `/email/history/${encodeURIComponent(draftId)}/`,
      config
    );
    return data.data?.item;
  } catch (err) {
    throw toServiceError(err, 'Unable to load email history details.');
  }
}

export async function archiveEmailHistoryItem(draftId, isArchived) {
  try {
    await ensureCsrfToken();
    const body = isArchived === undefined ? {} : { is_archived: Boolean(isArchived) };
    const { data } = await apiClient.post(
      `/email/history/${encodeURIComponent(draftId)}/archive/`,
      body
    );
    return data.data?.item;
  } catch (err) {
    throw toServiceError(err, 'Unable to archive email draft.');
  }
}

export async function restoreEmailHistoryItem(draftId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/email/history/${encodeURIComponent(draftId)}/restore/`
    );
    return data.data?.item;
  } catch (err) {
    throw toServiceError(err, 'Unable to restore email draft.');
  }
}

export async function duplicateEmailHistoryItem(draftId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/email/history/${encodeURIComponent(draftId)}/duplicate/`
    );
    return data.data?.draft;
  } catch (err) {
    throw toServiceError(err, 'Unable to duplicate email draft.');
  }
}

export async function toggleEmailHistoryFavorite(draftId, isFavorite) {
  try {
    await ensureCsrfToken();
    const body = isFavorite === undefined ? {} : { is_favorite: Boolean(isFavorite) };
    const { data } = await apiClient.post(
      `/email/history/${encodeURIComponent(draftId)}/favorite/`,
      body
    );
    return data.data?.item;
  } catch (err) {
    throw toServiceError(err, 'Unable to update favorite status.');
  }
}

export async function deleteEmailHistoryItem(draftId, { permanent = false } = {}) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.delete(
      `/email/history/${encodeURIComponent(draftId)}/`,
      {
        params: permanent ? { permanent: 'true' } : undefined,
      }
    );
    return data.data;
  } catch (err) {
    throw toServiceError(
      err,
      permanent
        ? 'Unable to permanently delete email draft.'
        : 'Unable to move email draft to Trash.'
    );
  }
}
