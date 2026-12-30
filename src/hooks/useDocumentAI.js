import { useCallback, useEffect, useState } from 'react';
import { documentAIService } from '@/services/documentAIService';

export function useDocumentAI(selectedDocumentId = '') {
  const [documents, setDocuments] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [filters, setFilters] = useState({ q: '', documentType: 'all', status: 'all' });
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState('');

  const [activeDocument, setActiveDocument] = useState(null);
  const [interactions, setInteractions] = useState([]);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState('');

  const [busyAction, setBusyAction] = useState('');
  const [actionError, setActionError] = useState('');
  const [duplicateWarning, setDuplicateWarning] = useState(null);
  const [comparisonResult, setComparisonResult] = useState(null);

  const loadDocuments = useCallback(
    async (override = {}) => {
      const nextFilters = { ...filters, ...(override.filters || {}) };
      const nextPage = override.page ?? page;
      setLoadingList(true);
      setListError('');
      try {
        const hasSearch = Boolean(nextFilters.q && nextFilters.q.trim());
        const res = hasSearch
          ? await documentAIService.searchDocuments({
              q: nextFilters.q,
              documentType: nextFilters.documentType,
              status: nextFilters.status,
              page: nextPage,
              pageSize: 20,
            })
          : await documentAIService.listDocuments({
              documentType: nextFilters.documentType,
              status: nextFilters.status,
              page: nextPage,
              pageSize: 20,
            });
        const items = hasSearch ? res?.data?.results || [] : res?.data?.documents || [];
        setDocuments(items);
        setTotalCount(res?.data?.count ?? items.length);
        setHasNext(Boolean(res?.data?.has_next));
      } catch (err) {
        setListError(err?.message || 'Unable to load documents.');
      } finally {
        setLoadingList(false);
      }
    },
    [filters, page],
  );

  const loadDocumentDetail = useCallback(async (documentId) => {
    if (!documentId) {
      setActiveDocument(null);
      setInteractions([]);
      setDetailError('');
      return;
    }
    setLoadingDetail(true);
    setDetailError('');
    try {
      const res = await documentAIService.getDocument(documentId);
      setActiveDocument(res?.data?.document || null);
      setInteractions(res?.data?.interactions || []);
    } catch (err) {
      setDetailError(err?.message || 'Unable to load document details.');
      setActiveDocument(null);
      setInteractions([]);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    loadDocumentDetail(selectedDocumentId);
    setActionError('');
  }, [selectedDocumentId, loadDocumentDetail]);

  const updateFilters = useCallback((patch) => {
    setPage(1);
    setFilters((prev) => ({ ...prev, ...patch }));
  }, []);

  const uploadDocument = useCallback(
    async ({ file, title = '', retentionDays = null }) => {
      setBusyAction('upload');
      setActionError('');
      setDuplicateWarning(null);
      try {
        const res = await documentAIService.uploadDocument({ file, title, retentionDays });
        setDuplicateWarning(res?.data?.duplicate_warning || null);
        await loadDocuments({ page: 1 });
        return res?.data?.document || null;
      } catch (err) {
        setActionError(err?.message || 'Document upload failed.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [loadDocuments],
  );

  const summarizeDocument = useCallback(async (documentId, { style = 'short', forceRefresh = false } = {}) => {
    setBusyAction('summarize');
    setActionError('');
    try {
      const res = await documentAIService.summarizeDocument(documentId, { style, forceRefresh });
      const inter = res?.data?.interaction;
      if (inter) {
        setInteractions((prev) => [inter, ...prev.filter((item) => item.id !== inter.id)]);
      }
      return res?.data;
    } catch (err) {
      setActionError(err?.message || 'Summarization failed.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  const askQuestion = useCallback(async (documentId, question) => {
    setBusyAction('ask');
    setActionError('');
    try {
      const res = await documentAIService.askQuestion(documentId, { question });
      const inter = res?.data?.interaction;
      if (inter) {
        setInteractions((prev) => [inter, ...prev.filter((item) => item.id !== inter.id)]);
      }
      return res?.data;
    } catch (err) {
      setActionError(err?.message || 'Could not answer your question.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  const extractStructured = useCallback(
    async (documentId, { customFields = [], forceRefresh = false } = {}) => {
      setBusyAction('extract');
      setActionError('');
      try {
        const res = await documentAIService.extractStructured(documentId, {
          customFields,
          forceRefresh,
        });
        const inter = res?.data?.interaction;
        if (inter) {
          setInteractions((prev) => [inter, ...prev.filter((item) => item.id !== inter.id)]);
        }
        return res?.data;
      } catch (err) {
        setActionError(err?.message || 'Structured data extraction failed.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [],
  );

  const compareDocuments = useCallback(async ({ documentAId, documentBId, forceRefresh = false }) => {
    setBusyAction('compare');
    setActionError('');
    try {
      const res = await documentAIService.compareDocuments({
        documentAId,
        documentBId,
        forceRefresh,
      });
      setComparisonResult(res?.data?.comparison || null);
      return res?.data;
    } catch (err) {
      setActionError(err?.message || 'Document comparison failed.');
      throw err;
    } finally {
      setBusyAction('');
    }
  }, []);

  const deleteDocument = useCallback(
    async (documentId) => {
      setBusyAction('delete');
      setActionError('');
      try {
        await documentAIService.deleteDocument(documentId);
        if (activeDocument?.id === documentId) {
          setActiveDocument(null);
          setInteractions([]);
        }
        await loadDocuments();
      } catch (err) {
        setActionError(err?.message || 'Could not delete document.');
        throw err;
      } finally {
        setBusyAction('');
      }
    },
    [activeDocument, loadDocuments],
  );

  const refreshStatus = useCallback(async (documentId) => {
    try {
      const res = await documentAIService.getDocumentStatus(documentId);
      if (res?.data) {
        setActiveDocument((prev) => (prev && prev.id === documentId ? { ...prev, ...res.data } : prev));
      }
      return res?.data;
    } catch {
      return null;
    }
  }, []);

  return {
    documents,
    totalCount,
    page,
    hasNext,
    filters,
    loadingList,
    listError,
    activeDocument,
    interactions,
    loadingDetail,
    detailError,
    busyAction,
    actionError,
    duplicateWarning,
    comparisonResult,
    setPage,
    updateFilters,
    clearActionError: () => setActionError(''),
    clearDuplicateWarning: () => setDuplicateWarning(null),
    loadDocuments,
    loadDocumentDetail,
    uploadDocument,
    summarizeDocument,
    askQuestion,
    extractStructured,
    compareDocuments,
    deleteDocument,
    refreshStatus,
  };
}
