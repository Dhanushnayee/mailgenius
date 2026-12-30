import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';

function isCanceled(err) {
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError';
}

/**
 * Fetches synchronized Gmail labels and groups them into system folders, categories, and user labels.
 */
export function useGmailLabels({ enabled = true } = {}) {
  const [labels, setLabels] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const refresh = useCallback(
    async ({ signal } = {}) => {
      if (!enabled) return [];
      setLoading(true);
      setError(null);
      try {
        const items = await gmailService.getLabels({ signal });
        if (mountedRef.current) {
          setLabels(Array.isArray(items) ? items : []);
        }
        return items;
      } catch (err) {
        if (isCanceled(err)) return [];
        if (mountedRef.current) {
          setError(err);
        }
        return [];
      } finally {
        if (mountedRef.current) {
          setLoading(false);
        }
      }
    },
    [enabled],
  );

  useEffect(() => {
    if (!enabled) {
      setLabels([]);
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    refresh({ signal: controller.signal });
    return () => controller.abort();
  }, [enabled, refresh]);

  const labelsById = useMemo(() => {
    const map = {};
    labels.forEach((lbl) => {
      if (lbl?.gmail_label_id) {
        map[lbl.gmail_label_id] = lbl;
      }
    });
    return map;
  }, [labels]);

  const userLabels = useMemo(
    () => labels.filter((lbl) => lbl.label_type === 'user'),
    [labels],
  );

  const categoryLabels = useMemo(
    () => labels.filter((lbl) => lbl.folder_group === 'category'),
    [labels],
  );

  return {
    labels,
    labelsById,
    userLabels,
    categoryLabels,
    loading,
    error,
    refresh,
  };
}

export default useGmailLabels;
