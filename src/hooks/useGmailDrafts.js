import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

/**
 * Manages paginated read-only synchronized Gmail drafts and single-draft detail preview.
 * Strictly separated from internal editable MailGenius AI drafts (/app/email/drafts).
 */
export function useGmailDrafts({ enabled = true, pageSize = 20 } = {}) {
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: pageSize,
    total_items: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [query, setQuery] = useState('');
  const [includeDeleted, setIncludeDeleted] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [selectedDraft, setSelectedDraft] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fetchDrafts = useCallback(
    async ({ signal } = {}) => {
      if (!enabled) return null;
      setLoading(true);
      setError(null);
      try {
        const data = await gmailService.getDrafts(
          {
            page,
            page_size: pageSize,
            q: query,
            include_deleted: includeDeleted ? 'true' : 'false',
          },
          { signal },
        );
        if (mountedRef.current && data) {
          setItems(Array.isArray(data.items) ? data.items : []);
          if (data.pagination) {
            setPagination(data.pagination);
          }
        }
        return data;
      } catch (err) {
        if (isCanceled(err)) return null;
        if (mountedRef.current) {
          setError(err);
        }
        return null;
      } finally {
        if (mountedRef.current) {
          setLoading(false);
        }
      }
    },
    [enabled, page, pageSize, query, includeDeleted],
  );

  useEffect(() => {
    if (!enabled) {
      setItems([]);
      setSelectedDraft(null);
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    fetchDrafts({ signal: controller.signal });
    return () => controller.abort();
  }, [enabled, fetchDrafts]);

  const loadDraftDetail = useCallback(async (draftId) => {
    if (!draftId) {
      setSelectedDraft(null);
      return null;
    }
    setDetailLoading(true);
    setDetailError(null);
    try {
      const detail = await gmailService.getDraft(draftId);
      if (mountedRef.current) {
        setSelectedDraft(detail);
      }
      return detail;
    } catch (err) {
      if (isCanceled(err)) return null;
      if (mountedRef.current) {
        setDetailError(err);
      }
      return null;
    } finally {
      if (mountedRef.current) {
        setDetailLoading(false);
      }
    }
  }, []);

  const updateQuery = useCallback((nextQ) => {
    setQuery(nextQ);
    setPage(1);
  }, []);

  const toggleIncludeDeleted = useCallback((nextValue) => {
    setIncludeDeleted(Boolean(nextValue));
    setPage(1);
  }, []);

  return {
    items,
    pagination,
    query,
    includeDeleted,
    page,
    setPage,
    updateQuery,
    toggleIncludeDeleted,
    loading,
    error,
    refresh: fetchDrafts,
    selectedDraft,
    detailLoading,
    detailError,
    loadDraftDetail,
    clearSelectedDraft: () => setSelectedDraft(null),
  };
}

export default useGmailDrafts;
