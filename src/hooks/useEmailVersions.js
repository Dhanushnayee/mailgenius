import { useCallback, useEffect, useState } from 'react';
import {
  compareDraftVersions,
  createDraftVersionCheckpoint,
  deleteDraftVersion,
  listDraftVersions,
  restoreDraftVersion,
} from '../services/emailVersionService';

export function useEmailVersions(draftId) {
  const [draftMeta, setDraftMeta] = useState(null);
  const [versions, setVersions] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 30,
    total: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [comparison, setComparison] = useState(null);
  const [loading, setLoading] = useState(Boolean(draftId));
  const [comparing, setComparing] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [error, setError] = useState(null);
  const [compareError, setCompareError] = useState(null);

  const fetchVersions = useCallback(
    async (signal) => {
      if (!draftId) {
        setVersions([]);
        setDraftMeta(null);
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const data = await listDraftVersions(draftId, { page: 1, page_size: 50 }, { signal });
        setDraftMeta(data?.draft || null);
        setVersions(data?.items || []);
        setPagination(
          data?.pagination || {
            page: 1,
            page_size: 50,
            total: 0,
            total_pages: 1,
            has_next: false,
            has_previous: false,
          }
        );
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setError(err?.message || 'Unable to load draft versions.');
      } finally {
        setLoading(false);
      }
    },
    [draftId]
  );

  useEffect(() => {
    const controller = new AbortController();
    fetchVersions(controller.signal);
    return () => controller.abort();
  }, [fetchVersions]);

  const runComparison = useCallback(
    async ({ fromVersionId = null, toVersionId = null } = {}) => {
      if (!draftId) return null;
      setComparing(true);
      setCompareError(null);
      try {
        const data = await compareDraftVersions(draftId, { fromVersionId, toVersionId });
        setComparison(data);
        return data;
      } catch (err) {
        setCompareError(err?.message || 'Unable to compare selected versions.');
        return null;
      } finally {
        setComparing(false);
      }
    },
    [draftId]
  );

  const handleCreateCheckpoint = useCallback(
    async (changeDescription = '') => {
      if (!draftId) return null;
      setMutating(true);
      setError(null);
      try {
        const created = await createDraftVersionCheckpoint(draftId, { changeDescription });
        await fetchVersions();
        return created;
      } catch (err) {
        setError(err?.message || 'Unable to create version checkpoint.');
        throw err;
      } finally {
        setMutating(false);
      }
    },
    [draftId, fetchVersions]
  );

  const handleRestoreVersion = useCallback(
    async (versionId) => {
      if (!draftId) return null;
      setMutating(true);
      setError(null);
      try {
        const res = await restoreDraftVersion(draftId, versionId);
        await fetchVersions();
        return res;
      } catch (err) {
        setError(err?.message || 'Unable to restore draft version.');
        throw err;
      } finally {
        setMutating(false);
      }
    },
    [draftId, fetchVersions]
  );

  const handleDeleteVersion = useCallback(
    async (versionId) => {
      if (!draftId) return;
      setMutating(true);
      setError(null);
      try {
        await deleteDraftVersion(draftId, versionId);
        await fetchVersions();
      } catch (err) {
        setError(err?.message || 'Unable to delete version snapshot.');
        throw err;
      } finally {
        setMutating(false);
      }
    },
    [draftId, fetchVersions]
  );

  return {
    draftMeta,
    versions,
    pagination,
    comparison,
    setComparison,
    loading,
    comparing,
    mutating,
    error,
    compareError,
    refresh: fetchVersions,
    runComparison,
    handleCreateCheckpoint,
    handleRestoreVersion,
    handleDeleteVersion,
  };
}
