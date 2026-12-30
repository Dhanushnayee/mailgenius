import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Menu, Moon, Sun, X } from 'lucide-react';
import { PUBLIC_NAV_LINKS } from '@/app/navigation';
import { useTheme } from '@/hooks/useTheme';
import { useAuth } from '@/hooks/useAuth';
import { getAppName } from '@/utils/env';
import { BrandMark, Button } from '@/components/ui';
import { cn } from '@/utils/cn';

/**
 * Clean public layout enforcing the 3-zone single-row top bar contract:
 * [Brand wordmark] — [4 concise text links] — [1 primary CTA]
 */
export default function PublicLayout({ children = null }) {
  const appName = getAppName();
  const { isDark, toggleTheme } = useTheme();
  const { isAuthenticated, isEmailVerified } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!mobileMenuOpen) {
      return undefined;
    }
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMobileMenuOpen(false);
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [mobileMenuOpen]);

  return (
    <div className="flex min-h-dvh flex-col bg-[var(--color-background)] text-[var(--color-text-primary)]">
      <a href="#main-content" className="mg-skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-[var(--z-navbar)] border-b border-[var(--color-border)] bg-[var(--color-navbar)]/95 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-[var(--container-default)] items-center justify-between gap-8 px-4 sm:px-6 lg:px-8">
          {/* Zone 1: Single-line brand mark + wordmark */}
          <Link
            to="/"
            className="inline-flex shrink-0 items-center gap-2.5 text-[15px] font-semibold tracking-tight whitespace-nowrap text-[var(--color-text-primary)]"
          >
            <BrandMark size="sm" />
            <span className="font-display">{appName}</span>
          </Link>

          {/* Zone 2: 4 clean single-line text navigation links */}
          <nav aria-label="Public navigation" className="hidden items-center gap-7 md:flex">
            {PUBLIC_NAV_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'text-sm font-medium whitespace-nowrap shrink-0 transition-colors duration-[var(--duration-fast)]',
                    isActive
                      ? 'text-[var(--color-primary-soft-text)]'
                      : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:underline underline-offset-4',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          {/* Zone 3: 1 primary CTA (plus compact mobile menu button below md) */}
          <div className="flex shrink-0 items-center gap-2">
            <Button
              to={isAuthenticated && isEmailVerified ? '/app/dashboard' : '/login'}
              size="sm"
              className="hidden md:inline-flex"
            >
              {isAuthenticated && isEmailVerified ? 'Open Workspace' : 'Sign in'}
            </Button>
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
              aria-expanded={mobileMenuOpen}
              className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)] md:hidden"
            >
              {mobileMenuOpen ? (
                <X className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Menu className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {/* Responsive mobile menu panel */}
        {mobileMenuOpen && (
          <div className="border-t border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-4 md:hidden">
            <nav aria-label="Mobile public navigation" className="flex flex-col gap-1">
              {PUBLIC_NAV_LINKS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    cn(
                      'rounded-[var(--radius-md)] px-3 py-2.5 text-sm font-medium transition-colors',
                      isActive
                        ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                        : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                    )
                  }
                >
                  {item.label}
                </NavLink>
              ))}
              <NavLink
                to="/roadmap"
                className="rounded-[var(--radius-md)] px-3 py-2.5 text-sm font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              >
                Roadmap
              </NavLink>
            </nav>
            <div className="mt-3 flex flex-col gap-2 border-t border-[var(--color-border)] pt-3">
              {isAuthenticated && isEmailVerified ? (
                <Button to="/app/dashboard" fullWidth>
                  Open Workspace
                </Button>
              ) : (
                <>
                  <Button to="/register" fullWidth>
                    Create account
                  </Button>
                  <Button to="/login" variant="outline" fullWidth>
                    Sign in
                  </Button>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="w-full min-w-0 flex-1">
        {children || <Outlet />}
      </main>

      <footer className="border-t border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="mx-auto flex max-w-[var(--container-default)] flex-col gap-4 px-4 py-6 text-xs text-[var(--color-text-muted)] sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-medium text-[var(--color-text-secondary)]">{appName}</span>
            <span aria-hidden="true">·</span>
            <span>AI-powered email productivity platform</span>
          </div>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            <Link to="/roadmap" className="transition-colors hover:text-[var(--color-text-primary)]">
              Roadmap
            </Link>
            <Link to="/login" className="transition-colors hover:text-[var(--color-text-primary)]">
              Sign in
            </Link>
            <Link to="/register" className="transition-colors hover:text-[var(--color-text-primary)]">
              Create account
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--color-border)] px-2 py-1 text-xs font-medium text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              {isDark ? (
                <Sun className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Moon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              )}
              <span>{isDark ? 'Light mode' : 'Dark mode'}</span>
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
