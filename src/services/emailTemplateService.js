import apiClient, { ensureCsrfToken, normalizeApiError } from './apiClient';

/**
 * Phase 13 Email Template Library REST API service.
 * Communicates strictly with /api/v1/templates/ endpoints.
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

export async function listTemplates(params = {}, config = {}) {
  try {
    const { data } = await apiClient.get('/templates/', { params, ...config });
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to load email templates.');
  }
}

export async function getTemplateCategories(config = {}) {
  try {
    const { data } = await apiClient.get('/templates/categories/', config);
    return data.data?.groups || [];
  } catch (err) {
    throw toServiceError(err, 'Unable to load template categories.');
  }
}

export async function getTemplate(templateId, config = {}) {
  try {
    const { data } = await apiClient.get(
      `/templates/${encodeURIComponent(templateId)}/`,
      config
    );
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to load email template.');
  }
}

export async function createTemplate(payload) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post('/templates/', payload);
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to create email template.');
  }
}

export async function updateTemplate(templateId, payload) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.patch(
      `/templates/${encodeURIComponent(templateId)}/`,
      payload
    );
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to update email template.');
  }
}

export async function deleteTemplate(templateId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.delete(
      `/templates/${encodeURIComponent(templateId)}/`
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to delete email template.');
  }
}

export async function duplicateTemplate(templateId) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/templates/${encodeURIComponent(templateId)}/duplicate/`
    );
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to duplicate email template.');
  }
}

export async function previewTemplate(
  templateId,
  { variables = {}, strictRequired = false, recordUsage = false } = {}
) {
  try {
    await ensureCsrfToken();
    const { data } = await apiClient.post(
      `/templates/${encodeURIComponent(templateId)}/preview/`,
      {
        variables,
        strict_required: strictRequired,
        record_usage: recordUsage,
      }
    );
    return data.data;
  } catch (err) {
    throw toServiceError(err, 'Unable to render template preview.');
  }
}

export async function toggleTemplateFavorite(templateId, isFavorite) {
  try {
    await ensureCsrfToken();
    const body = isFavorite === undefined ? {} : { is_favorite: Boolean(isFavorite) };
    const { data } = await apiClient.post(
      `/templates/${encodeURIComponent(templateId)}/favorite/`,
      body
    );
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to update template favorite status.');
  }
}

export async function toggleTemplateArchive(templateId, isArchived) {
  try {
    await ensureCsrfToken();
    const body = isArchived === undefined ? {} : { is_archived: Boolean(isArchived) };
    const { data } = await apiClient.post(
      `/templates/${encodeURIComponent(templateId)}/archive/`,
      body
    );
    return data.data?.template;
  } catch (err) {
    throw toServiceError(err, 'Unable to update template archive status.');
  }
}
