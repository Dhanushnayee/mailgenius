import { useCallback, useEffect, useState } from 'react';
import {
  deleteTemplate,
  duplicateTemplate,
  getTemplateCategories,
  listTemplates,
  toggleTemplateArchive,
  toggleTemplateFavorite,
} from '../services/emailTemplateService';

const DEFAULT_FILTERS = {
  q: '',
  category: '',
  category_group: '',
  tag: '',
  is_favorite: '',
  is_archived: 'false',
  sort: 'recently_modified',
  page: 1,
  page_size: 24,
};

export function useEmailTemplates(initialFilters = {}) {
  const [filters, setFilters] = useState({ ...DEFAULT_FILTERS, ...initialFilters });
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({ active: 0, favorites: 0, archived: 0 });
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 24,
    total: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [categoriesLoading, setCategoriesLoading] = useState(true);
  const [actionId, setActionId] = useState(null);
  const [error, setError] = useState(null);

  const fetchTemplates = useCallback(async (activeFilters, signal) => {
    setLoading(true);
    setError(null);
    try {
      const params = { ...activeFilters };
      if (!params.q) delete params.q;
      if (!params.category) delete params.category;
      if (!params.category_group) delete params.category_group;
      if (!params.tag) delete params.tag;
      if (params.is_favorite === '') delete params.is_favorite;
      if (params.is_archived === '') delete params.is_archived;

      const data = await listTemplates(params, { signal });
      setItems(data?.items || []);
      setCounts(data?.counts || { active: 0, favorites: 0, archived: 0 });
      setPagination(
        data?.pagination || {
          page: 1,
          page_size: 24,
          total: 0,
          total_pages: 1,
          has_next: false,
          has_previous: false,
        }
      );
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
      setError(err?.message || 'Unable to load templates.');
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchCategories = useCallback(async (signal) => {
    setCategoriesLoading(true);
    try {
      const groups = await getTemplateCategories({ signal });
      setCategories(groups || []);
    } catch {
      // Fall back silently; static taxonomy remains available
    } finally {
      setCategoriesLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchTemplates(filters, controller.signal);
    }, filters.q ? 220 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, fetchTemplates]);

  useEffect(() => {
    const controller = new AbortController();
    fetchCategories(controller.signal);
    return () => controller.abort();
  }, [fetchCategories]);

  const updateFilters = useCallback((patch) => {
    setFilters((prev) => ({
      ...prev,
      ...patch,
      page: patch.page !== undefined ? patch.page : 1,
    }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters({ ...DEFAULT_FILTERS, ...initialFilters });
  }, [initialFilters]);

  const refresh = useCallback(() => {
    fetchTemplates(filters);
    fetchCategories();
  }, [fetchTemplates, fetchCategories, filters]);

  const handleToggleFavorite = useCallback(
    async (templateId) => {
      setActionId(templateId);
      try {
        const updated = await toggleTemplateFavorite(templateId);
        setItems((prev) => prev.map((t) => (t.id === templateId ? updated : t)));
        refresh();
        return updated;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleToggleArchive = useCallback(
    async (templateId) => {
      setActionId(templateId);
      try {
        const updated = await toggleTemplateArchive(templateId);
        refresh();
        return updated;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleDuplicate = useCallback(
    async (templateId) => {
      setActionId(templateId);
      try {
        const clone = await duplicateTemplate(templateId);
        refresh();
        return clone;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleDelete = useCallback(
    async (templateId) => {
      setActionId(templateId);
      try {
        await deleteTemplate(templateId);
        refresh();
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  return {
    filters,
    updateFilters,
    resetFilters,
    items,
    counts,
    pagination,
    categories,
    loading,
    categoriesLoading,
    actionId,
    error,
    refresh,
    handleToggleFavorite,
    handleToggleArchive,
    handleDuplicate,
    handleDelete,
  };
}
