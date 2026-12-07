import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChevronDown, ChevronRight, PanelLeftClose, PanelLeftOpen, PenLine, Shield, X } from 'lucide-react';
import { SIDEBAR_NAV_GROUPS } from '@/app/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useSidebar } from '@/hooks/useSidebar';
import { getAppName } from '@/utils/env';
import { BrandMark, Tooltip } from '@/components/ui';
import SidebarItem from './SidebarItem';
import { cn } from '@/utils/cn';

const GROUP_STORAGE_KEY = 'mg_sidebar_groups_v1';

function readStoredCollapsedGroups() {
  try {
    const raw = window.localStorage.getItem(GROUP_STORAGE_KEY);
    if (!raw) {
      return {};
    }
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function groupContainsPath(group, pathname) {
  return group.items.some((item) => {
    if (pathname === item.to) {
      return true;
    }
    if (item.matchPrefix && pathname.startsWith(item.matchPrefix)) {
      return true;
    }
    if (Array.isArray(item.children)) {
      return item.children.some((child) => pathname === child.to);
    }
    return false;
  });
}

function SidebarNavList({ isCollapsed, onNavigate }) {
  const { pathname } = useLocation();
  const { user } = useAuth();
  const isAdminUser = Boolean(user?.role === 'admin' || user?.is_staff);
  const [collapsedGroups, setCollapsedGroups] = useState(readStoredCollapsedGroups);

  const activeGroupId = useMemo(() => {
    const found = SIDEBAR_NAV_GROUPS.find((group) => groupContainsPath(group, pathname));
    return found?.id || null;
  }, [pathname]);

  const toggleGroup = useCallback((groupId) => {
    setCollapsedGroups((prev) => {
      const next = { ...prev, [groupId]: !prev[groupId] };
      try {
        window.localStorage.setItem(GROUP_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage errors in restricted frames
      }
      return next;
    });
  }, []);

  return (
    <div className="space-y-3.5">
      {SIDEBAR_NAV_GROUPS.map((group, groupIndex) => {
        const isGroupCollapsed =
          !isCollapsed && group.id !== 'overview' && group.id !== activeGroupId && Boolean(collapsedGroups[group.id]);

        return (
          <div key={group.id}>
            {!isCollapsed ? (
              group.id === 'overview' ? (
                <p className="mb-1.5 px-2.5 text-[11px] font-semibold tracking-[0.04em] text-[var(--color-text-muted)]">
                  {group.label}
                </p>
              ) : (
                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  aria-expanded={!isGroupCollapsed}
                  className="mb-1 flex w-full items-center justify-between rounded-[var(--radius-sm)] px-2.5 py-1 text-[11px] font-semibold tracking-[0.04em] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
                >
                  <span>{group.label}</span>
                  {isGroupCollapsed ? (
                    <ChevronRight className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                  )}
                </button>
              )
            ) : (
              groupIndex > 0 && (
                <div
                  aria-hidden="true"
                  className="mx-auto my-2 h-px w-7 bg-[var(--color-border)]"
                />
              )
            )}

            {!isGroupCollapsed && (
              <ul className="space-y-0.5">
                {group.items.map((item) => (
                  <SidebarItem
                    key={item.id}
                    item={item}
                    isCollapsed={isCollapsed}
                    onNavigate={onNavigate}
                  />
                ))}
              </ul>
            )}
          </div>
        );
      })}

      {isAdminUser && (
        <div className="border-t border-[var(--color-border)] pt-3">
          {!isCollapsed && (
            <p className="mb-1.5 px-2.5 text-[11px] font-semibold tracking-[0.04em] text-[var(--color-text-muted)]">
              Administration
            </p>
          )}
          <ul className="space-y-0.5">
            <SidebarItem
              item={{
                id: 'admin-console',
                label: 'Admin Console',
                to: '/admin',
                matchPrefix: '/admin',
                icon: Shield,
                implemented: true,
              }}
              isCollapsed={isCollapsed}
              onNavigate={onNavigate}
            />
          </ul>
        </div>
      )}
    </div>
  );
}

/**
 * Persistent collapsible desktop Sidebar and responsive mobile slide-over Drawer.
 * Features brand header with collapse control, collapsible navigation groups,
 * nested route highlighting, collapsed tooltips, and independent vertical scrolling.
 */
export default function Sidebar() {
  const appName = getAppName();
  const { collapsed, toggleCollapsed, mobileOpen, closeMobile } = useSidebar();
  const location = useLocation();
  const closeBtnRef = useRef(null);

  useEffect(() => {
    closeMobile();
  }, [location.pathname, closeMobile]);

  useEffect(() => {
    if (!mobileOpen) {
      return undefined;
    }
    const frame = window.requestAnimationFrame(() => {
      closeBtnRef.current?.focus();
    });
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        closeMobile();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [mobileOpen, closeMobile]);

  return (
    <>
      {/* Desktop persistent collapsible sidebar with independent scroll */}
      <aside
        data-sidebar="desktop"
        aria-label="Primary sidebar"
        className={cn(
          'hidden h-full shrink-0 flex-col overflow-hidden border-r border-[var(--color-border)] bg-[var(--color-sidebar)] lg:flex',
          collapsed ? 'w-[var(--sidebar-width-collapsed)]' : 'w-[var(--sidebar-width)]',
        )}
      >
        {/* Brand header with MailGenius AI logo, name, and collapse/expand control */}
        <div
          className={cn(
            'flex h-[var(--navbar-height)] shrink-0 items-center border-b border-[var(--color-border)]',
            collapsed ? 'justify-center px-2' : 'justify-between gap-2 px-3.5',
          )}
        >
          {collapsed ? (
            <Tooltip content="Expand sidebar" side="right">
              <button
                type="button"
                onClick={toggleCollapsed}
                aria-label="Expand sidebar"
                aria-expanded={false}
                className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              >
                <PanelLeftOpen className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </Tooltip>
          ) : (
            <>
              <Link
                to="/app/dashboard"
                className="inline-flex min-w-0 items-center gap-2.5 rounded-[var(--radius-md)] py-1 text-[15px] font-semibold tracking-tight whitespace-nowrap text-[var(--color-text-primary)]"
              >
                <BrandMark size="sm" />
                <span className="font-display truncate">{appName}</span>
              </Link>

              <Tooltip content="Collapse sidebar" side="right">
                <button
                  type="button"
                  onClick={toggleCollapsed}
                  aria-label="Collapse sidebar"
                  aria-expanded={true}
                  className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
                >
                  <PanelLeftClose className="h-[17px] w-[17px]" strokeWidth={1.75} aria-hidden="true" />
                </button>
              </Tooltip>
            </>
          )}
        </div>

        {/* Pinned primary Compose Email CTA */}
        <div className="shrink-0 border-b border-[var(--color-border)] p-2.5">
          {collapsed ? (
            <Tooltip content="Compose Email" side="right" className="w-full justify-center">
              <Link
                to="/app/email/compose"
                aria-label="Compose Email"
                className="mx-auto flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] bg-[var(--color-primary)] text-[var(--color-primary-foreground)] transition-colors hover:bg-[var(--color-primary-hover)]"
              >
                <PenLine className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
              </Link>
            </Tooltip>
          ) : (
            <Link
              to="/app/email/compose"
              className="flex h-9 w-full items-center justify-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-primary)] px-3 text-[13px] font-medium whitespace-nowrap text-[var(--color-primary-foreground)] shadow-[var(--shadow-xs)] transition-colors hover:bg-[var(--color-primary-hover)]"
            >
              <PenLine className="h-4 w-4 shrink-0" strokeWidth={1.85} aria-hidden="true" />
              <span>Compose Email</span>
            </Link>
          )}
        </div>

        {/* Independently scrollable navigation list */}
        <nav
          data-scroll-region="sidebar"
          aria-label="Workspace navigation"
          className="mg-scroll-region min-h-0 flex-1 overflow-y-auto px-2.5 py-3"
        >
          <SidebarNavList isCollapsed={collapsed} />
        </nav>

        {/* Quiet pinned footer link */}
        {!collapsed && (
          <div className="shrink-0 border-t border-[var(--color-border)] px-3.5 py-2.5 text-xs text-[var(--color-text-muted)]">
            <Link
              to="/roadmap"
              className="flex items-center justify-between transition-colors hover:text-[var(--color-text-primary)]"
            >
              <span>Product Roadmap</span>
              <span className="font-code text-[11px]">20 Phases</span>
            </Link>
          </div>
        )}
      </aside>

      {/* Mobile & tablet slide-over drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-[var(--z-drawer)] flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Workspace navigation"
        >
          <div
            aria-hidden="true"
            onClick={closeMobile}
            className="fixed inset-0 bg-[var(--color-backdrop)] backdrop-blur-[1px]"
          />

          <aside className="relative z-10 flex h-full w-[var(--drawer-width)] max-w-[85vw] flex-col overflow-hidden border-r border-[var(--color-border)] bg-[var(--color-sidebar)] shadow-[var(--shadow-lg)]">
            <div className="flex h-[var(--navbar-height)] shrink-0 items-center justify-between border-b border-[var(--color-border)] px-3.5">
              <Link
                to="/app/dashboard"
                onClick={closeMobile}
                className="inline-flex items-center gap-2.5 text-[15px] font-semibold tracking-tight whitespace-nowrap text-[var(--color-text-primary)]"
              >
                <BrandMark size="sm" />
                <span className="font-display">{appName}</span>
              </Link>
              <button
                ref={closeBtnRef}
                type="button"
                onClick={closeMobile}
                aria-label="Close navigation menu"
                className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              >
                <X className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>

            <div className="shrink-0 border-b border-[var(--color-border)] p-3">
              <Link
                to="/app/email/compose"
                onClick={closeMobile}
                className="flex h-10 w-full items-center justify-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-primary)] px-3 text-sm font-medium whitespace-nowrap text-[var(--color-primary-foreground)] transition-colors hover:bg-[var(--color-primary-hover)]"
              >
                <PenLine className="h-4 w-4 shrink-0" strokeWidth={1.85} aria-hidden="true" />
                <span>Compose Email</span>
              </Link>
            </div>

            <nav
              aria-label="Mobile workspace navigation"
              className="mg-scroll-region min-h-0 flex-1 overflow-y-auto px-3 py-3"
            >
              <SidebarNavList isCollapsed={false} onNavigate={closeMobile} />
            </nav>

            <div className="shrink-0 border-t border-[var(--color-border)] px-4 py-3 text-xs text-[var(--color-text-muted)]">
              <Link
                to="/roadmap"
                onClick={closeMobile}
                className="flex items-center justify-between transition-colors hover:text-[var(--color-text-primary)]"
              >
                <span>Product Roadmap</span>
                <span className="font-code text-[11px]">20 Phases</span>
              </Link>
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
