import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft, Moon, Sun } from 'lucide-react';
import { useTheme } from '@/hooks/useTheme';
import { getAppName } from '@/utils/env';
import { BrandMark } from '@/components/ui';

/**
 * Centered minimal layout shell for authentication route placeholders
 * (/register, /login, /verify-email, /forgot-password, /reset-password).
 */
export default function AuthLayout({ children = null }) {
  const appName = getAppName();
  const { isDark, toggleTheme } = useTheme();

  return (
    <div className="flex min-h-dvh flex-col bg-[var(--color-background)] text-[var(--color-text-primary)]">
      <a href="#main-content" className="mg-skip-link">
        Skip to main content
      </a>

      <header className="flex h-14 shrink-0 items-center justify-between px-4 sm:px-6">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-[13px] font-medium whitespace-nowrap text-[var(--color-text-secondary)] transition-colors hover:text-[var(--color-text-primary)]"
        >
          <ArrowLeft className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          <span>Back to {appName}</span>
        </Link>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
          className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
        >
          {isDark ? (
            <Sun className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Moon className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>
      </header>

      <main
        id="main-content"
        className="flex flex-1 flex-col items-center justify-center px-4 py-8 sm:px-6"
      >
        <div className="w-full max-w-[440px] space-y-6">
          <div className="flex items-center justify-center gap-2.5">
            <BrandMark size="md" />
            <span className="font-display text-lg font-semibold tracking-tight text-[var(--color-text-primary)]">
              {appName}
            </span>
          </div>

          {children || <Outlet />}
        </div>
      </main>

      <footer className="px-4 py-5 text-center text-xs text-[var(--color-text-muted)]">
        Protected with Argon2 password hashing and HttpOnly session cookies.
      </footer>
    </div>
  );
}
