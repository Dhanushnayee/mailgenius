import { NavLink, Outlet } from 'react-router-dom';
import { Bell, Database, Link2, PenLine, Shield, SlidersHorizontal, UserCog } from 'lucide-react';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import { cn } from '@/utils/cn';

const SETTINGS_NAV_ITEMS = [
  {
    to: '/app/settings/account',
    label: 'Account',
    description: 'Details & email',
    icon: UserCog,
  },
  {
    to: '/app/settings/writing',
    label: 'AI Writing',
    description: 'Tone & signature',
    icon: PenLine,
  },
  {
    to: '/app/settings/application',
    label: 'Application',
    description: 'Theme & formats',
    icon: SlidersHorizontal,
  },
  {
    to: '/app/settings/notifications',
    label: 'Notifications',
    description: 'Alert switches',
    icon: Bell,
  },
  {
    to: '/app/settings/connected-accounts',
    label: 'Connected Accounts',
    description: 'Google OAuth & links',
    icon: Link2,
  },
  {
    to: '/app/settings/security',
    label: 'Security',
    description: 'Password & sessions',
    icon: Shield,
  },
  {
    to: '/app/settings/privacy',
    label: 'Privacy & Data',
    description: 'Export & delete',
    icon: Database,
  },
];

/**
 * Shared responsive Settings layout pairing a focused sub-navigation sidebar
 * with dedicated Phase 06 settings routes inside the AppShell main scroll pane.
 */
export default function SettingsLayout() {
  return (
    <PageContainer size="wide">
      <PageHeader
        breadcrumbs={[{ label: 'Account' }, { label: 'Settings' }]}
        title="Settings"
        description="Manage your account details, email writing defaults, application theme, security, and privacy."
      />

      <div className="grid min-w-0 grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Sub-navigation */}
        <aside aria-label="Settings sections" className="min-w-0 lg:col-span-3">
          <nav className="flex gap-1 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible lg:pb-0">
            {SETTINGS_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    cn(
                      'group flex shrink-0 items-center gap-2.5 rounded-[var(--radius-md)] border px-3 py-2 text-[13px] font-medium transition-colors',
                      'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
                      isActive
                        ? 'border-[var(--color-primary-soft-border)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                        : 'border-transparent text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      <Icon
                        className={cn(
                          'h-4 w-4 shrink-0',
                          isActive
                            ? 'text-[var(--color-primary-soft-text)]'
                            : 'text-[var(--color-text-muted)] group-hover:text-[var(--color-text-primary)]',
                        )}
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <span className="min-w-0 whitespace-nowrap lg:flex-1 lg:truncate">
                        {item.label}
                      </span>
                    </>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </aside>

        {/* Active settings section page */}
        <div className="min-w-0 lg:col-span-9">
          <Outlet />
        </div>
      </div>
    </PageContainer>
  );
}
