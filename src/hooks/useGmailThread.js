import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

/**
 * Fetches a synchronized Gmail conversation thread with chronologically ordered, paginated messages.
 */
export function useGmailThread(threadId, { enabled = true, pageSize = 25 } = {}) {
  const [thread, setThread] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    setPage(1);
  }, [threadId]);

  const fetchThread = useCallback(
    async ({ signal } = {}) => {
      if (!enabled || !threadId) return null;
      setLoading(true);
      setError(null);
      try {
        const data = await gmailService.getThread(
          threadId,
          { page, page_size: pageSize },
          { signal },
        );
        if (mountedRef.current) {
          setThread(data);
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
    [enabled, threadId, page, pageSize],
  );

  useEffect(() => {
    if (!enabled || !threadId) {
      setThread(null);
      setError(null);
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    fetchThread({ signal: controller.signal });
    return () => controller.abort();
  }, [enabled, threadId, fetchThread]);

  return {
    thread,
    page,
    setPage,
    loading,
    error,
    refresh: fetchThread,
  };
}

export default useGmailThread;
