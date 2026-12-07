import apiClient, { ensureCsrfToken } from '@/services/apiClient';

/**
 * REST API client for Phase 17 Module A: Resume AI (/api/v1/resume/*).
 */
export const resumeService = {
  async listResumes({ signal } = {}) {
    const response = await apiClient.get('/resume/', { signal });
    return response.data;
  },

  async uploadResume({ file, title = '', parentResumeId = null, retentionDays = null, onUploadProgress } = {}) {
    await ensureCsrfToken();
    const formData = new FormData();
    formData.append('file', file);
    if (title && title.trim()) formData.append('title', title.trim());
    if (parentResumeId) formData.append('parent_resume_id', parentResumeId);
    if (retentionDays) formData.append('retention_days', String(retentionDays));

    const response = await apiClient.post('/resume/upload/', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    });
    return response.data;
  },

  async getResume(resumeId, { signal } = {}) {
    const response = await apiClient.get(`/resume/${encodeURIComponent(resumeId)}/`, { signal });
    return response.data;
  },

  async updateResume(resumeId, payload) {
    await ensureCsrfToken();
    const response = await apiClient.patch(`/resume/${encodeURIComponent(resumeId)}/`, payload);
    return response.data;
  },

  async deleteResume(resumeId) {
    await ensureCsrfToken();
    const response = await apiClient.delete(`/resume/${encodeURIComponent(resumeId)}/`);
    return response.data;
  },

  async parseResume(resumeId, { forceRefresh = false } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/resume/${encodeURIComponent(resumeId)}/parse/`, {
      force_refresh: forceRefresh,
    });
    return response.data;
  },

  async analyzeResume(resumeId, { targetRole = '', forceRefresh = false } = {}) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/resume/${encodeURIComponent(resumeId)}/analyze/`, {
      target_role: targetRole,
      force_refresh: forceRefresh,
    });
    return response.data;
  },

  async matchJobDescription(resumeId, { jobTitle = '', jobDescription, forceRefresh = false }) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/resume/${encodeURIComponent(resumeId)}/match-job/`, {
      job_title: jobTitle,
      job_description: jobDescription,
      force_refresh: forceRefresh,
    });
    return response.data;
  },

  async improveResume(
    resumeId,
    { focusArea = 'overall', targetRole = '', jobDescription = '', additionalInstructions = '' } = {},
  ) {
    await ensureCsrfToken();
    const response = await apiClient.post(`/resume/${encodeURIComponent(resumeId)}/improve/`, {
      focus_area: focusArea,
      target_role: targetRole,
      job_description: jobDescription,
      additional_instructions: additionalInstructions,
    });
    return response.data;
  },

  async getHistory(resumeId, { analysisType = '' } = {}) {
    const params = {};
    if (analysisType) params.analysis_type = analysisType;
    const response = await apiClient.get(`/resume/${encodeURIComponent(resumeId)}/history/`, { params });
    return response.data;
  },

  async compareResumes(resumeId, { otherResumeId = '', versionAId = '', versionBId = '' } = {}) {
    const params = {};
    if (otherResumeId) params.other_resume_id = otherResumeId;
    if (versionAId) params.version_a_id = versionAId;
    if (versionBId) params.version_b_id = versionBId;
    const response = await apiClient.get(`/resume/${encodeURIComponent(resumeId)}/compare/`, { params });
    return response.data;
  },

  async exportReport(resumeId, { format = 'markdown', analysisId = '' } = {}) {
    const params = { format };
    if (analysisId) params.analysis_id = analysisId;
    const response = await apiClient.get(`/resume/${encodeURIComponent(resumeId)}/export/`, { params });
    return response.data;
  },
};

export default resumeService;
