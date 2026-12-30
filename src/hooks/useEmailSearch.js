import { useCallback, useEffect, useState } from 'react';
import {
  getSearchSuggestions,
  searchEmailsAndTemplates,
} from '../services/emailSearchService';

const RECENT_SEARCHES_KEY = 'mg_phase13_recent_searches_v1';
const MAX_RECENT_SEARCHES = 6;

function loadRecentSearches() {
  try {
    const raw = window.localStorage.getItem(RECENT_SEARCHES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((s) => typeof s === 'string').slice(0, MAX_RECENT_SEARCHES) : [];
  } catch {
    return [];
  }
}

function saveRecentSearches(items) {
  try {
    window.localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(items.slice(0, MAX_RECENT_SEARCHES)));
  } catch {
    // Ignore storage quota / private mode restrictions
  }
}

export const DEFAULT_SEARCH_FILTERS = {
  q: '',
  scope: 'all',
  category: '',
  status: '',
  is_favorite: '',
  is_archived: '',
  ai_generated: '',
  source_type: '',
  recipient: '',
  created_from: '',
  created_to: '',
  modified_from: '',
  modified_to: '',
  sort: 'relevance',
  page: 1,
  page_size: 20,
};

export function useEmailSearch(initialFilters = {}) {
  const [filters, setFilters] = useState({ ...DEFAULT_SEARCH_FILTERS, ...initialFilters });
  const [results, setResults] = useState([]);
  const [counts, setCounts] = useState({ total: 0, drafts: 0, templates: 0 });
  const [terms, setTerms] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [suggestions, setSuggestions] = useState([]);
  const [recentSearches, setRecentSearches] = useState(() => loadRecentSearches());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const recordRecentSearch = useCallback((term) => {
    const cleaned = String(term || '').trim();
    if (cleaned.length < 2) return;
    setRecentSearches((prev) => {
      const next = [cleaned, ...prev.filter((item) => item.toLowerCase() !== cleaned.toLowerCase())].slice(
        0,
        MAX_RECENT_SEARCHES
      );
      saveRecentSearches(next);
      return next;
    });
  }, []);

  const clearRecentSearches = useCallback(() => {
    setRecentSearches([]);
    saveRecentSearches([]);
  }, []);

  const runSearch = useCallback(async (activeFilters, signal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await searchEmailsAndTemplates(activeFilters, { signal });
      setResults(data?.items || []);
      setCounts(data?.counts || { total: 0, drafts: 0, templates: 0 });
      setTerms(data?.terms || []);
      setPagination(
        data?.pagination || {
          page: 1,
          page_size: 20,
          total: 0,
          total_pages: 1,
          has_next: false,
          has_previous: false,
        }
      );
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
      setError(err?.message || 'Unable to run search.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      runSearch(filters, controller.signal);
    }, filters.q ? 240 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, runSearch]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const list = await getSearchSuggestions(filters.q, { signal: controller.signal });
        setSuggestions(list);
      } catch {
        // Non-blocking suggestions
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters.q]);

  const updateFilters = useCallback((patch) => {
    setFilters((prev) => ({
      ...prev,
      ...patch,
      page: patch.page !== undefined ? patch.page : 1,
    }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters({ ...DEFAULT_SEARCH_FILTERS });
  }, []);

  const submitQuery = useCallback(
    (queryText) => {
      const cleaned = String(queryText || '').trim();
      if (cleaned) recordRecentSearch(cleaned);
      updateFilters({ q: cleaned });
    },
    [recordRecentSearch, updateFilters]
  );

  return {
    filters,
    updateFilters,
    resetFilters,
    submitQuery,
    results,
    counts,
    terms,
    pagination,
    suggestions,
    recentSearches,
    clearRecentSearches,
    loading,
    error,
    refresh: () => runSearch(filters),
  };
}
