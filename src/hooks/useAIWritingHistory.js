import { useCallback, useEffect, useState } from 'react';
import { aiWritingService } from '@/services/aiWritingService';

/**
 * Fetches paginated, privacy-minimized Phase 11 writing improvement history
 * owned strictly by the authenticated user.
 */
export function useAIWritingHistory({ operation = '', pageSize = 8, enabled = true } = {}) {
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchHistory = useCallback(
    async ({ targetPage = page, targetOperation = operation, signal } = {}) => {
      if (!enabled) return;
      setLoading(true);
      setError(null);
      try {
        const res = await aiWritingService.listHistory({
          operation: targetOperation,
          page: targetPage,
          pageSize,
          signal,
        });
        const data = res?.data;
        const rows = Array.isArray(data?.items)
          ? data.items
          : Array.isArray(data?.results)
            ? data.results
            : Array.isArray(data)
              ? data
              : [];
        setItems(rows);
        setCount(Number(data?.pagination?.total_items ?? data?.count ?? rows.length) || 0);
      } catch (err) {
        if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED') {
          return;
        }
        setError(err?.message || 'Unable to load writing improvement history.');
      } finally {
        setLoading(false);
      }
    },
    [enabled, operation, page, pageSize],
  );

  useEffect(() => {
    setPage(1);
  }, [operation]);

  useEffect(() => {
    if (!enabled) return undefined;
    const controller = new AbortController();
    fetchHistory({ targetPage: page, targetOperation: operation, signal: controller.signal });
    return () => controller.abort();
  }, [enabled, page, operation, fetchHistory]);

  return {
    items,
    count,
    page,
    pageSize,
    loading,
    error,
    setPage,
    refresh: () => fetchHistory({ targetPage: page, targetOperation: operation }),
  };
}

export default useAIWritingHistory;
