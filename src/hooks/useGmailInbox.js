import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

const DEFAULT_FILTERS = {
  q: '',
  sender: '',
  date_from: '',
  date_to: '',
  unread: '',
  starred: '',
  important: '',
  has_attachments: '',
  sort: 'newest',
  page: 1,
  page_size: 20,
};

/**
 * Loads paginated synchronized Gmail messages for Inbox or a specific Gmail label,
 * with server-side search, filtering, sorting, and AbortController cancellation.
 */
export function useGmailInbox({ enabled = true, labelId = null, initialFilters = {} } = {}) {
  const [filters, setFilters] = useState(() => ({
    ...DEFAULT_FILTERS,
    ...initialFilters,
  }));
  const [items, setItems] = useState([]);
  const [activeLabel, setActiveLabel] = useState(null);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 20,
    total_items: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // Reset to page 1 when switching folders/labels
  useEffect(() => {
    setFilters((prev) => (prev.page === 1 ? prev : { ...prev, page: 1 }));
  }, [labelId]);

  const fetchMessages = useCallback(
    async ({ signal } = {}) => {
      if (!enabled) return null;
      setLoading(true);
      setError(null);
      try {
        const params = {
          page: filters.page,
          page_size: filters.page_size,
          q: filters.q,
          sender: filters.sender,
          date_from: filters.date_from,
          date_to: filters.date_to,
          unread: filters.unread,
          starred: filters.starred,
          important: filters.important,
          has_attachments: filters.has_attachments,
          sort: filters.sort,
        };

        const data = labelId
          ? await gmailService.getLabelMessages(labelId, params, { signal })
          : await gmailService.getInbox({ ...params, label: 'INBOX' }, { signal });

        if (mountedRef.current && data) {
          setItems(Array.isArray(data.items) ? data.items : []);
          setActiveLabel(data.label || null);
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
    [enabled, labelId, filters],
  );

  useEffect(() => {
    if (!enabled) {
      setItems([]);
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    fetchMessages({ signal: controller.signal });
    return () => controller.abort();
  }, [enabled, fetchMessages]);

  const updateFilters = useCallback((patch) => {
    setFilters((prev) => ({
      ...prev,
      ...patch,
      page: patch.page !== undefined ? patch.page : 1,
    }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters({ ...DEFAULT_FILTERS });
  }, []);

  const setPage = useCallback((nextPage) => {
    setFilters((prev) => ({ ...prev, page: Math.max(1, Number(nextPage) || 1) }));
  }, []);

  const hasActiveFilters = Boolean(
    filters.q ||
      filters.sender ||
      filters.date_from ||
      filters.date_to ||
      filters.unread ||
      filters.starred ||
      filters.important ||
      filters.has_attachments ||
      (filters.sort && filters.sort !== 'newest'),
  );

  return {
    items,
    activeLabel,
    pagination,
    filters,
    hasActiveFilters,
    loading,
    error,
    updateFilters,
    resetFilters,
    setPage,
    refresh: fetchMessages,
  };
}

export default useGmailInbox;
