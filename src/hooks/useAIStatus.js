import { useCallback, useEffect, useState } from 'react';
import aiService from '@/services/aiService';

/**
 * React hook managing server-side AI engine readiness and real connectivity testing.
 */
export function useAIStatus({ autoLoad = true, onTestComplete = null } = {}) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(autoLoad);
  const [error, setError] = useState(null);

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [testError, setTestError] = useState(null);

  const fetchStatus = useCallback(async ({ signal } = {}) => {
    setLoading(true);
    setError(null);
    try {
      const response = await aiService.getStatus({ signal });
      const data = response?.data ?? null;
      setStatus(data);
      return data;
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') {
        return null;
      }
      setError(err);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!autoLoad) return undefined;
    const controller = new AbortController();
    fetchStatus({ signal: controller.signal });
    return () => controller.abort();
  }, [autoLoad, fetchStatus]);

  const runConnectionTest = useCallback(async () => {
    setTesting(true);
    setTestError(null);
    try {
      const response = await aiService.testConnection();
      const result = response?.data ?? null;
      setTestResult(result);
      await fetchStatus();
      if (typeof onTestComplete === 'function') {
        await onTestComplete(result);
      }
      return result;
    } catch (err) {
      setTestError(err);
      setTestResult(null);
      await fetchStatus();
      if (typeof onTestComplete === 'function') {
        await onTestComplete(null);
      }
      return null;
    } finally {
      setTesting(false);
    }
  }, [fetchStatus, onTestComplete]);

  return {
    status,
    loading,
    error,
    refresh: fetchStatus,
    testing,
    testResult,
    testError,
    runConnectionTest,
  };
}

export default useAIStatus;
