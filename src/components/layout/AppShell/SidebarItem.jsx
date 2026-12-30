import { NavLink, useLocation } from 'react-router-dom';
import { Tooltip } from '@/components/ui';
import { cn } from '@/utils/cn';

/**
 * Single modular sidebar navigation item supporting collapsed tooltips,
 * prefix/exact active matching, optional nested child items, and real numeric badge counts.
 */
export default function SidebarItem({ item, isCollapsed, onNavigate, badgeCount = null }) {
  const { pathname } = useLocation();
  const Icon = item.icon;
  const hasChildren = Array.isArray(item.children) && item.children.length > 0;

  const isPrefixActive = item.matchPrefix ? pathname.startsWith(item.matchPrefix) : false;
  const isChildActive = hasChildren
    ? item.children.some((child) => pathname === child.to)
    : false;
  const showRealBadge = typeof badgeCount === 'number' && badgeCount > 0;

  const linkEl = (
    <NavLink
      to={item.to}
      end={Boolean(item.matchExact)}
      onClick={onNavigate}
      className={({ isActive }) => {
        const active = isActive || isPrefixActive;
        return cn(
          'group flex items-center rounded-[var(--radius-md)] text-[13px] font-medium transition-colors duration-[var(--duration-fast)]',
          'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
          isCollapsed ? 'mx-auto h-9 w-9 justify-center' : 'h-9 w-full gap-2.5 px-2.5',
          active
            ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
            : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
        );
      }}
      aria-label={isCollapsed ? item.label : undefined}
    >
      {({ isActive }) => {
        const active = isActive || isPrefixActive;
        return (
          <>
            <Icon
              className={cn(
                'h-[17px] w-[17px] shrink-0',
                active
                  ? 'text-[var(--color-primary-soft-text)]'
                  : 'text-[var(--color-text-muted)] group-hover:text-[var(--color-text-primary)]',
              )}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            {!isCollapsed && (
              <>
                <span className="min-w-0 flex-1 truncate whitespace-nowrap">{item.label}</span>
                {showRealBadge && (
                  <span className="font-code shrink-0 text-[11px] font-semibold text-[var(--color-primary-soft-text)] tabular-nums">
                    {badgeCount > 99 ? '99+' : badgeCount}
                  </span>
                )}
              </>
            )}
          </>
        );
      }}
    </NavLink>
  );

  return (
    <li>
      {isCollapsed ? (
        <Tooltip content={item.label} side="right" className="w-full justify-center">
          {linkEl}
        </Tooltip>
      ) : (
        <>
          {linkEl}
          {hasChildren && (pathname === item.to || isChildActive) && (
            <ul className="mt-0.5 ml-4 space-y-0.5 border-l border-[var(--color-border)] pl-2.5">
              {item.children.map((child) => (
                <li key={child.id}>
                  <NavLink
                    to={child.to}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      cn(
                        'flex h-8 w-full items-center rounded-[var(--radius-sm)] px-2 text-xs font-medium whitespace-nowrap transition-colors duration-[var(--duration-fast)]',
                        isActive
                          ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                          : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                      )
                    }
                  >
                    <span className="truncate">{child.label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </li>
  );
}
