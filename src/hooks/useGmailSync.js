import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';
import { googleIntegrationService } from '@/services/googleIntegrationService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

/**
 * Manages read-only Gmail authorization status, synchronization lifecycle,
 * polling while active, sync history, and incremental Gmail OAuth consent.
 */
export function useGmailSync({ autoLoad = true, loadHistory = false, pollIntervalMs = 4000 } = {}) {
  const [status, setStatus] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(autoLoad);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const refreshStatus = useCallback(async ({ silent = false, signal } = {}) => {
    if (!silent) {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await gmailService.getSyncStatus({ signal });
      if (mountedRef.current && data) {
        setStatus(data);
      }
      return data;
    } catch (err) {
      if (isCanceled(err)) return null;
      if (mountedRef.current) {
        setError(err);
      }
      return null;
    } finally {
      if (mountedRef.current && !silent) {
        setLoading(false);
      }
    }
  }, []);

  const refreshHistory = useCallback(async ({ limit = 20, signal } = {}) => {
    setHistoryLoading(true);
    try {
      const items = await gmailService.getSyncHistory({ limit, signal });
      if (mountedRef.current) {
        setHistory(Array.isArray(items) ? items : []);
      }
      return items;
    } catch (err) {
      if (isCanceled(err)) return [];
      return [];
    } finally {
      if (mountedRef.current) {
        setHistoryLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    if (!autoLoad) return undefined;
    const controller = new AbortController();
    refreshStatus({ signal: controller.signal });
    if (loadHistory) {
      refreshHistory({ signal: controller.signal });
    }
    return () => controller.abort();
  }, [autoLoad, loadHistory, refreshStatus, refreshHistory]);

  // Poll gently only while backend reports an active synchronization run
  useEffect(() => {
    if (!status?.is_syncing || !pollIntervalMs) return undefined;
    const timer = setInterval(() => {
      refreshStatus({ silent: true });
      if (loadHistory) {
        refreshHistory();
      }
    }, pollIntervalMs);
    return () => clearInterval(timer);
  }, [status?.is_syncing, pollIntervalMs, loadHistory, refreshStatus, refreshHistory]);

  const startSync = useCallback(
    async (config = {}) => {
      setActionLoading(true);
      setError(null);
      try {
        const result = await gmailService.startSync(config);
        if (mountedRef.current && result?.status) {
          setStatus(result.status);
        } else {
          await refreshStatus({ silent: true });
        }
        if (loadHistory) {
          await refreshHistory();
        }
        return result;
      } catch (err) {
        if (mountedRef.current) {
          setError(err);
        }
        throw err;
      } finally {
        if (mountedRef.current) {
          setActionLoading(false);
        }
      }
    },
    [loadHistory, refreshStatus, refreshHistory],
  );

  const refreshSync = useCallback(async () => {
    setActionLoading(true);
    setError(null);
    try {
      const result = await gmailService.refreshSync();
      if (mountedRef.current && result?.status) {
        setStatus(result.status);
      } else {
        await refreshStatus({ silent: true });
      }
      if (loadHistory) {
        await refreshHistory();
      }
      return result;
    } catch (err) {
      if (mountedRef.current) {
        setError(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setActionLoading(false);
      }
    }
  }, [loadHistory, refreshStatus, refreshHistory]);

  const pauseSync = useCallback(async () => {
    setActionLoading(true);
    setError(null);
    try {
      const result = await gmailService.pauseSync();
      if (mountedRef.current && result?.status) {
        setStatus(result.status);
      } else {
        await refreshStatus({ silent: true });
      }
      return result;
    } catch (err) {
      if (mountedRef.current) {
        setError(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setActionLoading(false);
      }
    }
  }, [refreshStatus]);

  const resumeSync = useCallback(async () => {
    setActionLoading(true);
    setError(null);
    try {
      const result = await gmailService.resumeSync();
      if (mountedRef.current && result?.status) {
        setStatus(result.status);
      } else {
        await refreshStatus({ silent: true });
      }
      return result;
    } catch (err) {
      if (mountedRef.current) {
        setError(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setActionLoading(false);
      }
    }
  }, [refreshStatus]);

  const authorizeGmail = useCallback(async ({ returnTarget = 'inbox' } = {}) => {
    setActionLoading(true);
    setError(null);
    try {
      const payload = await googleIntegrationService.initiateConnect({
        mode: 'authorize_gmail',
        returnTarget,
      });
      if (payload?.authorization_url && typeof window !== 'undefined') {
        window.location.assign(payload.authorization_url);
      }
      return payload;
    } catch (err) {
      if (mountedRef.current) {
        setError(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setActionLoading(false);
      }
    }
  }, []);

  const connectGoogle = useCallback(async ({ returnTarget = 'inbox' } = {}) => {
    setActionLoading(true);
    setError(null);
    try {
      const payload = await googleIntegrationService.initiateConnect({
        mode: 'connect',
        returnTarget,
      });
      if (payload?.authorization_url && typeof window !== 'undefined') {
        window.location.assign(payload.authorization_url);
      }
      return payload;
    } catch (err) {
      if (mountedRef.current) {
        setError(err);
      }
      throw err;
    } finally {
      if (mountedRef.current) {
        setActionLoading(false);
      }
    }
  }, []);

  return {
    status,
    history,
    loading,
    historyLoading,
    actionLoading,
    error,
    uiState: status?.ui_state || 'not_connected',
    isAuthorized: Boolean(status?.gmail_authorized && !status?.requires_reauthorization),
    isSyncing: Boolean(status?.is_syncing),
    initialSyncCompleted: Boolean(status?.initial_sync_completed),
    refreshStatus,
    refreshHistory,
    startSync,
    refreshSync,
    pauseSync,
    resumeSync,
    authorizeGmail,
    connectGoogle,
  };
}

export default useGmailSync;
