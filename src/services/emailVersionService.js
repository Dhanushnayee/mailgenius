import apiClient, { ensureCsrfToken, normalizeApiError } from './apiClient';

/**
 * Phase 13 Email Draft Version Management & Visual Comparison API service.
 * Communicates strictly with /api/v1/email/drafts/<id>/versions/ endpoints.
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

export async function listDraftVersions(draftId, params = {}, config = {}) {
  try {
    const { data } = await apiClient.get(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/`,
      {
        params,
        ...config,
      }
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to load draft version history.');
  }
}

export async function getDraftVersion(draftId, versionId, config = {}) {
  try {
    const { data } = await apiClient.get(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/${encodeURIComponent(versionId)}/`,
      config
    );
    return data.data?.version;
  } catch (err) {
    throw toServiceError(err, 'Unable to load version details.');
  }
}

export async function createDraftVersionCheckpoint(
  draftId,
  { changeDescription = '', changeSource = 'manual_checkpoint' } = {}
) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/`,
      {
        change_description: changeDescription,
        change_source: changeSource,
      }
    );
    return data.data?.version;
  } catch (err) {
    throw toServiceError(err, 'Unable to create version checkpoint.');
  }
}

export async function restoreDraftVersion(draftId, versionId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/${encodeURIComponent(versionId)}/restore/`
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to restore selected version.');
  }
}

export async function compareDraftVersions(
  draftId,
  { fromVersionId = null, toVersionId = null } = {},
  config = {}
) {
  try {
    const params = {};
    if (fromVersionId) params.from_version_id = fromVersionId;
    if (toVersionId) params.to_version_id = toVersionId;
    const { data } = await apiClient.get(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/compare/`,
      {
        params,
        ...config,
      }
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to compare draft versions.');
  }
}

export async function deleteDraftVersion(draftId, versionId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.delete(
      `/email/drafts/${encodeURIComponent(draftId)}/versions/${encodeURIComponent(versionId)}/`
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to delete version snapshot.');
  }
}
