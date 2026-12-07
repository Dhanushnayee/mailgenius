import { useCallback, useEffect, useState } from 'react';
import aiService from '@/services/aiService';

/**
 * React hook fetching real caller-scoped AI usage summaries and paginated request history.
 */
export function useAIUsage({ autoLoad = true, pageSize = 10 } = {}) {
  const [summary, setSummary] = useState(null);
  const [requests, setRequests] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(autoLoad);
  const [error, setError] = useState(null);

  const loadUsage = useCallback(
    async ({ targetPage = page, signal } = {}) => {
      setLoading(true);
      setError(null);
      try {
        const [summaryResp, requestsResp] = await Promise.all([
          aiService.getUsageSummary({ signal }),
          aiService.getRequests({ page: targetPage, pageSize, signal }),
        ]);
        setSummary(summaryResp?.data ?? null);
        setRequests(requestsResp?.data?.items ?? []);
        setPagination(requestsResp?.data?.pagination ?? null);
        return summaryResp?.data ?? null;
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') {
          return null;
        }
        setError(err);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [page, pageSize],
  );

  useEffect(() => {
    if (!autoLoad) return undefined;
    const controller = new AbortController();
    loadUsage({ targetPage: page, signal: controller.signal });
    return () => controller.abort();
  }, [autoLoad, loadUsage, page]);

  const refresh = useCallback(() => loadUsage({ targetPage: page }), [loadUsage, page]);

  return {
    summary,
    requests,
    pagination,
    page,
    setPage,
    loading,
    error,
    refresh,
  };
}

export default useAIUsage;
