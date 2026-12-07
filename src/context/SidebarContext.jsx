import { useCallback, useEffect, useMemo, useState } from 'react';
import { SidebarContext } from '@/context/contexts';

const SIDEBAR_STORAGE_KEY = 'mg_sidebar_collapsed';

function readStoredCollapsed() {
  try {
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

/**
 * Manages desktop sidebar collapse state (persisted locally as a UI preference)
 * and mobile slide-over navigation drawer state.
 */
export function SidebarProvider({ children }) {
  const [collapsed, setCollapsedState] = useState(readStoredCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);

  const setCollapsed = useCallback((nextValue) => {
    setCollapsedState((prev) => {
      const resolved = typeof nextValue === 'function' ? nextValue(prev) : Boolean(nextValue);
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(resolved));
      } catch {
        // Ignore storage access errors
      }
      return resolved;
    });
  }, []);

  const toggleCollapsed = useCallback(() => {
    setCollapsed((prev) => !prev);
  }, [setCollapsed]);

  const openMobile = useCallback(() => setMobileOpen(true), []);
  const closeMobile = useCallback(() => setMobileOpen(false), []);
  const toggleMobile = useCallback(() => setMobileOpen((prev) => !prev), []);

  // Automatically close mobile drawer when resizing up to desktop lg breakpoint
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) {
      return undefined;
    }
    const mq = window.matchMedia('(min-width: 1024px)');
    const handleChange = (event) => {
      if (event.matches) {
        setMobileOpen(false);
      }
    };
    mq.addEventListener('change', handleChange);
    return () => mq.removeEventListener('change', handleChange);
  }, []);

  const value = useMemo(
    () => ({
      collapsed,
      mobileOpen,
      setCollapsed,
      toggleCollapsed,
      openMobile,
      closeMobile,
      toggleMobile,
    }),
    [collapsed, mobileOpen, setCollapsed, toggleCollapsed, openMobile, closeMobile, toggleMobile],
  );

  return <SidebarContext.Provider value={value}>{children}</SidebarContext.Provider>;
}
