import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  HelpCircle,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sun,
} from 'lucide-react';
import { getBreadcrumbsForPath } from '@/app/navigation';
import { useTheme } from '@/hooks/useTheme';
import { useSidebar } from '@/hooks/useSidebar';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import { getAppName } from '@/utils/env';
import { BrandMark, Breadcrumbs, Tooltip } from '@/components/ui';
import NotificationPanel from './NotificationPanel';
import QuickSearchModal from './QuickSearchModal';
import UserMenu from './UserMenu';

/**
 * Persistent single-row Top Navbar (56px) for the authenticated application shell.
 * Includes sidebar toggle, live breadcrumbs, global search entry point,
 * notifications panel, help link, theme quick toggle, and real user menu.
 */
export default function Navbar() {
  const appName = getAppName();
  const { pathname } = useLocation();
  const { isDark, toggleTheme } = useTheme();
  const { collapsed, toggleCollapsed, openMobile } = useSidebar();
  const userProfile = useOptionalUserProfile();
  const [searchOpen, setSearchOpen] = useState(false);

  const breadcrumbs = getBreadcrumbsForPath(pathname);

  // Global Cmd/Ctrl+K shortcut for quick workspace navigation
  useEffect(() => {
    const handleKeyDown = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleThemeToggle = () => {
    const nextTheme = isDark ? 'light' : 'dark';
    toggleTheme();
    if (userProfile?.preferences && typeof userProfile.updatePreferences === 'function') {
      userProfile.updatePreferences({ theme: nextTheme }).catch(() => {
        // Local theme preference stays active if background sync fails.
      });
    }
  };

  return (
    <>
      <header className="z-[var(--z-navbar)] flex h-[var(--navbar-height)] w-full shrink-0 items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-navbar)] px-3 sm:px-4">
        {/* Left: Sidebar toggle, mobile brand mark, and contextual breadcrumbs */}
        <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
          {/* Mobile drawer toggle */}
          <button
            type="button"
            onClick={openMobile}
            aria-label="Open navigation menu"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)] lg:hidden"
          >
            <Menu className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          </button>

          {/* Mobile brand link (desktop brand lives in persistent Sidebar header) */}
          <Link
            to="/app/dashboard"
            className="inline-flex shrink-0 items-center gap-2 rounded-[var(--radius-md)] py-1 text-[15px] font-semibold tracking-tight whitespace-nowrap text-[var(--color-text-primary)] lg:hidden"
          >
            <BrandMark size="sm" />
            <span className="font-display hidden sm:inline">{appName}</span>
          </Link>

          {/* Desktop sidebar toggle inside Navbar */}
          <Tooltip content={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} side="bottom">
            <button
              type="button"
              onClick={toggleCollapsed}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!collapsed}
              className="hidden h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)] lg:inline-flex"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <PanelLeftClose className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              )}
            </button>
          </Tooltip>

          {/* Live route breadcrumbs */}
          <div className="hidden min-w-0 md:block">
            <Breadcrumbs items={breadcrumbs} />
          </div>
        </div>

        {/* Center/Right: Global Search + Utility Actions + User Menu */}
        <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
          {/* Desktop global search trigger */}
          <button
            type="button"
            onClick={() => setSearchOpen(true)}
            aria-label="Open global workspace search"
            className="mr-1 hidden h-9 w-56 items-center justify-between gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 text-[13px] text-[var(--color-text-muted)] transition-colors hover:border-[var(--color-border-strong)] hover:text-[var(--color-text-secondary)] md:flex xl:w-72"
          >
            <span className="flex min-w-0 items-center gap-2">
              <Search className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <span className="truncate">Search workspace...</span>
            </span>
            <kbd className="font-code shrink-0 rounded-[4px] border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 py-0.5 text-[11px] text-[var(--color-text-muted)]">
              ⌘K
            </kbd>
          </button>

          {/* Mobile search icon trigger */}
          <button
            type="button"
            onClick={() => setSearchOpen(true)}
            aria-label="Open global workspace search"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)] md:hidden"
          >
            <Search className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
          </button>

          {/* Help & Support shortcut */}
          <Tooltip content="Help & Support" side="bottom">
            <Link
              to="/app/help"
              aria-label="Help and Support"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              <HelpCircle className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
            </Link>
          </Tooltip>

          {/* Theme quick toggle */}
          <Tooltip content={isDark ? 'Switch to light theme' : 'Switch to dark theme'} side="bottom">
            <button
              type="button"
              onClick={handleThemeToggle}
              aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              {isDark ? (
                <Sun className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Moon className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              )}
            </button>
          </Tooltip>

          {/* Notification Panel */}
          <NotificationPanel />

          {/* User profile photo, name, and dropdown menu */}
          <UserMenu />
        </div>
      </header>

      <QuickSearchModal open={searchOpen} onClose={() => setSearchOpen(false)} />
    </>
  );
}
