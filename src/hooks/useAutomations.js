import { useCallback, useEffect, useState } from 'react';
import automationService from '@/services/automationService';
import { extractApiError } from '@/constants/phase18';

export function useAutomations() {
  const [filters, setFilters] = useState({ status: 'all', search: '' });
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({ all: 0, active: 0, paused: 0, needs_approval: 0 });
  const [templates, setTemplates] = useState([]);
  const [capabilities, setCapabilities] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [error, setError] = useState('');

  const fetchList = useCallback(async (overrideFilters) => {
    const active = overrideFilters || filters;
    setLoading(true);
    setError('');
    try {
      const data = await automationService.list(active);
      setItems(data?.items || []);
      setCounts((prev) => ({ ...prev, ...(data?.counts || {}) }));
    } catch (err) {
      setError(extractApiError(err, 'Failed to load automation rules.').message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  const fetchTemplates = useCallback(async () => {
    try {
      const data = await automationService.getTemplates();
      setTemplates(data?.templates || []);
      setCapabilities(data || null);
    } catch {
      // keep static fallback catalog if offline
    }
  }, []);

  useEffect(() => {
    fetchList(filters);
  }, [fetchList, filters]);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  const createRule = useCallback(async (payload) => {
    const created = await automationService.create(payload);
    await fetchList();
    return created;
  }, [fetchList]);

  const updateRule = useCallback(async (id, payload) => {
    setActionLoadingId(id);
    try {
      const updated = await automationService.update(id, payload);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const deleteRule = useCallback(async (id) => {
    setActionLoadingId(id);
    try {
      await automationService.remove(id);
      await fetchList();
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const pauseRule = useCallback(async (id) => {
    setActionLoadingId(id);
    try {
      const updated = await automationService.pause(id);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const resumeRule = useCallback(async (id) => {
    setActionLoadingId(id);
    try {
      const updated = await automationService.resume(id);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const approveSend = useCallback(async (id, payload) => {
    setActionLoadingId(id);
    try {
      const updated = await automationService.approveSend(id, payload);
      await fetchList();
      return updated;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  const runManually = useCallback(async (id, payload = {}) => {
    setActionLoadingId(id);
    try {
      const exec = await automationService.runManually(id, payload);
      await fetchList();
      return exec;
    } finally {
      setActionLoadingId(null);
    }
  }, [fetchList]);

  return {
    filters,
    setFilters,
    items,
    counts,
    templates,
    capabilities,
    loading,
    actionLoadingId,
    error,
    setError,
    refresh: fetchList,
    createRule,
    updateRule,
    deleteRule,
    pauseRule,
    resumeRule,
    approveSend,
    runManually,
  };
}

export default useAutomations;
