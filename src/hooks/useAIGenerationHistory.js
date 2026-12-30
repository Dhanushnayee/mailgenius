import { useCallback, useEffect, useState } from 'react';
import { aiEmailService } from '@/services/aiEmailService';

/**
 * Paginated, category-filterable hook for caller-owned Phase 10 AI email generation history.
 */
export function useAIGenerationHistory({ autoFetch = true, pageSize = 8 } = {}) {
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [categoryGroup, setCategoryGroup] = useState('');
  const [category, setCategory] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchHistory = useCallback(
    async ({
      nextPage = page,
      nextCategory = category,
      nextCategoryGroup = categoryGroup,
    } = {}) => {
      setIsLoading(true);
      setError('');
      try {
        const response = await aiEmailService.listGenerationHistory({
          page: nextPage,
          pageSize,
          category: nextCategory,
          categoryGroup: nextCategoryGroup,
        });
        const data = response?.data || {};
        const rows = Array.isArray(data.items)
          ? data.items
          : Array.isArray(data.results)
            ? data.results
            : [];
        setItems(rows);
        setCount(Number(data.pagination?.total_items ?? data.count ?? rows.length) || 0);
      } catch (err) {
        setError(err?.message || 'Unable to load generation history.');
      } finally {
        setIsLoading(false);
      }
    },
    [category, categoryGroup, page, pageSize],
  );

  useEffect(() => {
    if (!autoFetch) return;
    fetchHistory({ nextPage: page, nextCategory: category, nextCategoryGroup: categoryGroup });
  }, [autoFetch, category, categoryGroup, fetchHistory, page]);

  const totalPages = Math.max(1, Math.ceil(count / pageSize));

  return {
    items,
    count,
    page,
    totalPages,
    setPage,
    category,
    setCategory: (next) => {
      setCategory(next);
      setPage(1);
    },
    categoryGroup,
    setCategoryGroup: (next) => {
      setCategoryGroup(next);
      setCategory('');
      setPage(1);
    },
    isLoading,
    error,
    refresh: () =>
      fetchHistory({ nextPage: page, nextCategory: category, nextCategoryGroup: categoryGroup }),
  };
}

export default useAIGenerationHistory;
