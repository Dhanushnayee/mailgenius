import { useCallback, useEffect, useState } from 'react';
import { gmailService } from '@/services/gmailService';

/**
 * Fetches owner-scoped status metadata for a single Gmail send attempt and supports
 * strictly read-only reconciliation (`reconcileSend`, never auto-resending).
 */
export function useSendStatus(attemptId, { enabled = true } = {}) {
  const [attempt, setAttempt] = useState(null);
  const [loading, setLoading] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const [error, setError] = useState('');
  const [reconcileMessage, setReconcileMessage] = useState('');

  const fetchStatus = useCallback(
    async ({ signal } = {}) => {
      if (!attemptId) return null;
      setLoading(true);
      setError('');
      try {
        const data = await gmailService.getSendStatus(attemptId, { signal });
        setAttempt(data);
        return data;
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return null;
        setError(err?.message || 'Unable to load send status.');
        return null;
      } finally {
        setLoading(false);
      }
    },
    [attemptId],
  );

  useEffect(() => {
    if (!enabled || !attemptId) return undefined;
    const controller = new AbortController();
    fetchStatus({ signal: controller.signal });
    return () => controller.abort();
  }, [attemptId, enabled, fetchStatus]);

  const reconcile = useCallback(async () => {
    if (!attemptId || reconciling) return null;
    setReconciling(true);
    setReconcileMessage('');
    setError('');
    try {
      const result = await gmailService.reconcileSend(attemptId);
      if (result?.attempt) {
        setAttempt(result.attempt);
      }
      setReconcileMessage(result?.message || 'Reconciliation check finished.');
      return result;
    } catch (err) {
      setError(err?.message || 'Unable to check send status right now.');
      return null;
    } finally {
      setReconciling(false);
    }
  }, [attemptId, reconciling]);

  return {
    attempt,
    loading,
    reconciling,
    error,
    reconcileMessage,
    refresh: fetchStatus,
    reconcile,
  };
}

export default useSendStatus;
