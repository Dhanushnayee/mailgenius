import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

/**
 * Fetches an individual synchronized Gmail message (read-only) with sanitized HTML/plain-text body.
 */
export function useGmailMessage(messageId, { enabled = true } = {}) {
  const [message, setMessage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fetchMessage = useCallback(
    async ({ signal } = {}) => {
      if (!enabled || !messageId) return null;
      setLoading(true);
      setError(null);
      try {
        const data = await gmailService.getMessage(messageId, { includeBody: true, signal });
        if (mountedRef.current) {
          setMessage(data);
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
    [enabled, messageId],
  );

  useEffect(() => {
    if (!enabled || !messageId) {
      setMessage(null);
      setError(null);
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    fetchMessage({ signal: controller.signal });
    return () => controller.abort();
  }, [enabled, messageId, fetchMessage]);

  return {
    message,
    loading,
    error,
    refresh: fetchMessage,
  };
}

export default useGmailMessage;
