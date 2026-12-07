import { useCallback, useEffect, useState } from 'react';
import followupService from '@/services/followupService';
import { extractApiError } from '@/constants/phase18';

export function useFollowUps(initialFilters = {}) {
  const [filters, setFilters] = useState({
    section: 'all',
    priority: 'all',
    search: '',
    ...initialFilters,
  });
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({
    all: 0,
    overdue: 0,
    today: 0,
    upcoming: 0,
    snoozed: 0,
    completed: 0,
  });
  const [loading, setLoading] = useState(true);
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [error, setError] = useState('');

  const fetchList = useCallback(async (overrideFilters) => {
    const active = overrideFilters || filters;
    setLoading(true);
    setError('');
    try {
      const data = await followupService.list(active);
      setItems(data?.items || []);
      setCounts((prev) => ({ ...prev, ...(data?.counts || {}) }));
    } catch (err) {
      setError(extractApiError(err, 'Failed to load follow-up reminders.').message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchList(filters);
  }, [fetchList, filters]);

  const createFollowUp = useCallback(async (payload) => {
    const created = await followupService.create(payload);
    await fetchList();
    return created;
  }, [fetchList]);

  const updateFollowUp = useCallback(async (id, payload) => {
    setActionLoadingId(id);
    try {
      const updated = await followupService.update(id, payload);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const completeFollowUp = useCallback(async (id) => {
    setActionLoadingId(id);
    try {
      const updated = await followupService.complete(id);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const snoozeFollowUp = useCallback(async (id, payload) => {
    setActionLoadingId(id);
    try {
      const updated = await followupService.snooze(id, payload);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const cancelFollowUp = useCallback(async (id) => {
    setActionLoadingId(id);
    try {
      const updated = await followupService.cancel(id);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  return {
    filters,
    setFilters,
    items,
    counts,
    loading,
    actionLoadingId,
    error,
    setError,
    refresh: fetchList,
    createFollowUp,
    updateFollowUp,
    completeFollowUp,
    snoozeFollowUp,
    cancelFollowUp,
  };
}

export default useFollowUps;
