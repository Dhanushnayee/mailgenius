import { useCallback, useEffect, useState } from 'react';
import scheduledEmailService from '@/services/scheduledEmailService';
import { extractApiError } from '@/constants/phase18';

export function useScheduledEmails(initialFilters = {}) {
  const [filters, setFilters] = useState({
    status: 'all',
    search: '',
    dateFrom: '',
    dateTo: '',
    ...initialFilters,
  });
  const [items, setItems] = useState([]);
  const [statusCounts, setStatusCounts] = useState({});
  const [selectedId, setSelectedId] = useState(null);
  const [selectedItem, setSelectedItem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchList = useCallback(async (overrideFilters) => {
    const active = overrideFilters || filters;
    setLoading(true);
    setError('');
    try {
      const data = await scheduledEmailService.list(active);
      setItems(data?.items || []);
      setStatusCounts(data?.status_counts || {});
    } catch (err) {
      setError(extractApiError(err, 'Failed to load scheduled emails.').message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchList(filters);
  }, [fetchList, filters]);

  const loadDetail = useCallback(async (id) => {
    if (!id) {
      setSelectedId(null);
      setSelectedItem(null);
      return null;
    }
    setSelectedId(id);
    setDetailLoading(true);
    try {
      const detail = await scheduledEmailService.getById(id);
      setSelectedItem(detail);
      return detail;
    } catch (err) {
      setError(extractApiError(err, 'Failed to load scheduled email details.').message);
      return null;
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const reschedule = useCallback(async (id, payload) => {
    setActionLoading(true);
    try {
      const updated = await scheduledEmailService.reschedule(id, payload);
      setSelectedItem(updated);
      await fetchList();
      return updated;
    } finally {
      setActionLoading(false);
    }
  }, [fetchList]);

  const updateItem = useCallback(async (id, payload) => {
    setActionLoading(true);
    try {
      const updated = await scheduledEmailService.update(id, payload);
      setSelectedItem(updated);
      await fetchList();
      return updated;
    } finally {
      setActionLoading(false);
    }
  }, [fetchList]);

  const cancelItem = useCallback(async (id, reason = '') => {
    setActionLoading(true);
    try {
      const updated = await scheduledEmailService.cancel(id, reason);
      setSelectedItem(updated);
      await fetchList();
      return updated;
    } finally {
      setActionLoading(false);
    }
  }, [fetchList]);

  const reconcileItem = useCallback(async (id) => {
    setActionLoading(true);
    try {
      const result = await scheduledEmailService.reconcile(id);
      if (result?.scheduled_email) {
        setSelectedItem(result.scheduled_email);
      }
      await fetchList();
      return result;
    } finally {
      setActionLoading(false);
    }
  }, [fetchList]);

  return {
    filters,
    setFilters,
    items,
    statusCounts,
    selectedId,
    selectedItem,
    setSelectedItem,
    loading,
    detailLoading,
    actionLoading,
    error,
    setError,
    refresh: fetchList,
    loadDetail,
    reschedule,
    updateItem,
    cancelItem,
    reconcileItem,
  };
}

export default useScheduledEmails;
