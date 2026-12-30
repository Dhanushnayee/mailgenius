import { useCallback, useEffect, useState } from 'react';
import { resumeService } from '@/services/resumeService';

export function useResumeAI(selectedResumeId = '') {
  const [resumes, setResumes] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState('');

  const [activeResume, setActiveResume] = useState(null);
  const [analyses, setAnalyses] = useState([]);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState('');

  const [busyAction, setBusyAction] = useState('');
  const [actionError, setActionError] = useState('');
  const [duplicateWarning, setDuplicateWarning] = useState(null);
  const [comparison, setComparison] = useState(null);

  const loadResumes = useCallback(async () => {
    setLoadingList(true);
    setListError('');
    try {
      const res = await resumeService.listResumes();
      setResumes(res?.data?.resumes || []);
    } catch (err) {
      setListError(err?.message || 'Unable to load your uploaded resumes.');
    } finally {
      setLoadingList(false);
    }
  }, []);

  const loadResumeDetail = useCallback(async (resumeId) => {
    if (!resumeId) {
      setActiveResume(null);
      setAnalyses([]);
      setDetailError('');
      return;
    }
    setLoadingDetail(true);
    setDetailError('');
    try {
      const res = await resumeService.getResume(resumeId);
      setActiveResume(res?.data?.resume || null);
      setAnalyses(res?.data?.recent_analyses || []);
    } catch (err) {
      setDetailError(err?.message || 'Unable to load resume details.');
      setActiveResume(null);
      setAnalyses([]);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    loadResumes();
  }, [loadResumes]);

  useEffect(() => {
    loadResumeDetail(selectedResumeId);
    setComparison(null);
    setActionError('');
  }, [selectedResumeId, loadResumeDetail]);

  const uploadResume = useCallback(
    async ({ file, title = '', parentResumeId = null, retentionDays = null }) => {
      setBusyAction('upload');
      setActionError('');
      setDuplicateWarning(null);
      try {
        const res = await resumeService.uploadResume({ file, title, parentResumeId, retentionDays });
        const created = res?.data?.resume || null;
        setDuplicateWarning(res?.data?.duplicate_warning || null);
        await loadResumes();
        return created;
      } catch (err) {
        setActionError(err?.message || 'Resume upload failed.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [loadResumes],
  );

  const parseResume = useCallback(async (resumeId, { forceRefresh = false } = {}) => {
    setBusyAction('parse');
    setActionError('');
    try {
      const res = await resumeService.parseResume(resumeId, { forceRefresh });
      if (res?.data?.resume) setActiveResume(res.data.resume);
      await loadResumes();
      return res?.data;
    } catch (err) {
      setActionError(err?.message || 'Structured profile parsing failed.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, [loadResumes]);

  const analyzeResume = useCallback(
    async (resumeId, { targetRole = '', forceRefresh = false } = {}) => {
      setBusyAction('analyze');
      setActionError('');
      try {
        const res = await resumeService.analyzeResume(resumeId, { targetRole, forceRefresh });
        const analysis = res?.data?.analysis;
        if (analysis) {
          setAnalyses((prev) => [analysis, ...prev.filter((item) => item.id !== analysis.id)]);
        }
        await loadResumes();
        return res?.data;
      } catch (err) {
        setActionError(err?.message || 'Resume analysis failed.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [loadResumes],
  );

  const matchJob = useCallback(
    async (resumeId, { jobTitle = '', jobDescription, forceRefresh = false }) => {
      setBusyAction('match');
      setActionError('');
      try {
        const res = await resumeService.matchJobDescription(resumeId, {
          jobTitle,
          jobDescription,
          forceRefresh,
        });
        const analysis = res?.data?.analysis;
        if (analysis) {
          setAnalyses((prev) => [analysis, ...prev.filter((item) => item.id !== analysis.id)]);
        }
        return res?.data;
      } catch (err) {
        setActionError(err?.message || 'Job description match failed.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [],
  );

  const improveResume = useCallback(async (resumeId, options) => {
    setBusyAction('improve');
    setActionError('');
    try {
      const res = await resumeService.improveResume(resumeId, options);
      const analysis = res?.data?.analysis;
      if (analysis) {
        setAnalyses((prev) => [analysis, ...prev.filter((item) => item.id !== analysis.id)]);
      }
      return res?.data;
    } catch (err) {
      setActionError(err?.message || 'Resume improvement generation failed.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  const updateResume = useCallback(
    async (resumeId, payload) => {
      setBusyAction('update');
      setActionError('');
      try {
        const res = await resumeService.updateResume(resumeId, payload);
        if (res?.data?.resume) setActiveResume(res.data.resume);
        await loadResumes();
        return res?.data?.resume;
      } catch (err) {
        setActionError(err?.message || 'Could not update resume.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [loadResumes],
  );

  const deleteResume = useCallback(
    async (resumeId) => {
      setBusyAction('delete');
      setActionError('');
      try {
        await resumeService.deleteResume(resumeId);
        if (activeResume?.id === resumeId) {
          setActiveResume(null);
          setAnalyses([]);
        }
        await loadResumes();
      } catch (err) {
        setActionError(err?.message || 'Could not delete resume.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [activeResume, loadResumes],
  );

  const compareResumes = useCallback(async (resumeId, opts) => {
    setBusyAction('compare');
    setActionError('');
    try {
      const res = await resumeService.compareResumes(resumeId, opts);
      setComparison(res?.data?.comparison || null);
      return res?.data?.comparison;
    } catch (err) {
      setActionError(err?.message || 'Unable to compare resumes.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  const exportReport = useCallback(async (resumeId, { format = 'markdown', analysisId = '' } = {}) => {
    setBusyAction('export');
    setActionError('');
    try {
      const res = await resumeService.exportReport(resumeId, { format, analysisId });
      const payload = res?.data;
      if (!payload) return null;
      const content =
        payload.format === 'json'
          ? JSON.stringify(payload.payload, null, 2)
          : payload.content || '';
      const mime = payload.format === 'json' ? 'application/json' : 'text/markdown;charset=utf-8';
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = payload.filename || `resume-report.${format === 'json' ? 'json' : 'md'}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      return payload;
    } catch (err) {
      setActionError(err?.message || 'Report export failed.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  return {
    resumes,
    loadingList,
    listError,
    activeResume,
    analyses,
    loadingDetail,
    detailError,
    busyAction,
    actionError,
    duplicateWarning,
    comparison,
    clearActionError: () => setActionError(''),
    clearDuplicateWarning: () => setDuplicateWarning(null),
    loadResumes,
    loadResumeDetail,
    uploadResume,
    parseResume,
    analyzeResume,
    matchJob,
    improveResume,
    updateResume,
    deleteResume,
    compareResumes,
    exportReport,
  };
}
