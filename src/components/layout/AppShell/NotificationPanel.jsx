import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, CheckCheck, RefreshCw, Settings } from 'lucide-react';
import { notificationService } from '@/services/notificationService';
import { Dropdown, EmptyState, Skeleton, Tooltip } from '@/components/ui';
import { cn } from '@/utils/cn';

const CATEGORY_TABS = [
  { id: 'all', label: 'All' },
  { id: 'security', label: 'Security' },
  { id: 'billing', label: 'Billing' },
  { id: 'email', label: 'Email' },
  { id: 'automation', label: 'Automation' },
  { id: 'account', label: 'Account' },
];

/**
 * Shared Notification Panel popover backed by /api/v1/notifications/.
 * Displays real unread counts only when backend returns > 0 and never invents alerts.
 */
export default function NotificationPanel() {
  const [category, setCategory] = useState('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [payload, setPayload] = useState(null);
  const [hasFetched, setHasFetched] = useState(false);

  const loadNotifications = useCallback(async (selectedCategory) => {
    setLoading(true);
    setError('');
    try {
      const response = await notificationService.getNotifications({ category: selectedCategory });
      setPayload(response?.data ?? null);
      setHasFetched(true);
    } catch {
      setError('Unable to load notifications right now.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (hasFetched) {
      loadNotifications(category);
    }
  }, [category, hasFetched, loadNotifications]);

  const notifications = payload?.notifications || payload?.items || [];
  const unreadCount = typeof payload?.unread_count === 'number' ? payload.unread_count : 0;

  const handleMarkRead = async (item) => {
    if (item.is_read || typeof notificationService.markAsRead !== 'function') return;
    try {
      await notificationService.markAsRead(item.id);
      await loadNotifications(category);
    } catch {
      // Keep existing state on failure
    }
  };

  const handleMarkAllRead = async () => {
    if (unreadCount <= 0 || typeof notificationService.markAllAsRead !== 'function') return;
    try {
      await notificationService.markAllAsRead();
      await loadNotifications(category);
    } catch {
      // Keep existing state on failure
    }
  };

  return (
    <Dropdown
      role="dialog"
      label="Notifications"
      widthClass="w-80 sm:w-96"
      panelClassName="p-0"
      trigger={({ triggerProps, open }) => {
        const handleClick = (event) => {
          triggerProps.onClick?.(event);
          if (!open && !hasFetched) {
            loadNotifications(category);
          }
        };
        return (
          <Tooltip content="Notifications" side="bottom">
            <button
              type="button"
              aria-label={
                unreadCount > 0 ? `Notifications (${unreadCount} unread)` : 'Notifications'
              }
              className="relative inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              {...triggerProps}
              onClick={handleClick}
            >
              <Bell className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              {unreadCount > 0 && (
                <span className="font-code absolute top-1 right-1 inline-flex min-w-[16px] items-center justify-center rounded-full bg-[var(--color-primary)] px-1 text-[10px] leading-4 font-semibold text-[var(--color-primary-foreground)] tabular-nums">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </button>
          </Tooltip>
        );
      }}
    >
      {({ close }) => (
        <div>
          <div className="flex items-center justify-between border-b border-[var(--color-border)] px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                Notifications
              </span>
              {unreadCount > 0 && (
                <span className="font-code text-xs text-[var(--color-primary-soft-text)] tabular-nums">
                  {unreadCount} unread
                </span>
              )}
            </div>
            <div className="flex items-center gap-1">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  aria-label="Mark all notifications read"
                  className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
                >
                  <CheckCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                </button>
              )}
              <button
                type="button"
                onClick={() => loadNotifications(category)}
                aria-label="Refresh notifications"
                className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
              >
                <RefreshCw
                  className={cn('h-3.5 w-3.5', loading && 'animate-spin')}
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
              </button>
            </div>
          </div>

          {/* Category filter tabs */}
          <div
            role="tablist"
            aria-label="Notification categories"
            className="flex items-center gap-1 overflow-x-auto border-b border-[var(--color-border)] px-3 py-2"
          >
            {CATEGORY_TABS.map((tab) => {
              const active = category === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setCategory(tab.id)}
                  className={cn(
                    'shrink-0 rounded-[var(--radius-sm)] px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors',
                    active
                      ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                  )}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          {/* Content area */}
          <div className="mg-scroll-region max-h-72 overflow-y-auto">
            {loading ? (
              <div className="space-y-3 p-4">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-5/6" />
              </div>
            ) : error ? (
              <div className="p-4 text-center">
                <p className="text-xs text-[var(--color-danger)]">{error}</p>
                <button
                  type="button"
                  onClick={() => loadNotifications(category)}
                  className="mt-2 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
                >
                  Retry
                </button>
              </div>
            ) : notifications.length === 0 ? (
              <EmptyState
                compact
                icon={Bell}
                title="You're all caught up"
                description="Security alerts, billing notices, scheduled send confirmations, and follow-up reminders appear here."
              />
            ) : (
              <ul className="divide-y divide-[var(--color-border)]">
                {notifications.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => handleMarkRead(item)}
                      className={cn(
                        'w-full px-4 py-3 text-left transition-colors hover:bg-[var(--color-surface-hover)]',
                        item.is_read ? 'bg-transparent' : 'bg-[var(--color-primary-soft)]/40',
                      )}
                    >
                      <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
                        {item.title}
                      </p>
                      <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">
                        {item.message}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex items-center justify-between border-t border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5">
            <Link
              to="/app/notifications"
              onClick={close}
              className="text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
            >
              View all notifications
            </Link>
            <Link
              to="/app/settings/notifications"
              onClick={close}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
            >
              <Settings className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>Preferences</span>
            </Link>
          </div>
        </div>
      )}
    </Dropdown>
  );
}
