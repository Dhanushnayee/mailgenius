import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Archive,
  Bell,
  CheckCheck,
  Mail,
  MailOpen,
  RefreshCw,
  Settings,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import { notificationService } from '@/services/notificationService';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/ui';
import { cn } from '@/utils/cn';

const STATUS_TABS = [
  { id: 'all', label: 'All' },
  { id: 'unread', label: 'Unread' },
  { id: 'read', label: 'Read' },
  { id: 'archived', label: 'Archived' },
];

const CATEGORIES = [
  { id: 'all', label: 'All categories' },
  { id: 'security', label: 'Security' },
  { id: 'billing', label: 'Billing' },
  { id: 'account', label: 'Account' },
  { id: 'email', label: 'Email & Scheduling' },
  { id: 'followup', label: 'Follow-ups' },
  { id: 'automation', label: 'Automation' },
  { id: 'usage', label: 'Usage & Quotas' },
  { id: 'gmail', label: 'Gmail' },
];

function formatTimestamp(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function severityBadge(severity) {
  if (severity === 'error') return 'danger';
  if (severity === 'warning') return 'warning';
  if (severity === 'success') return 'success';
  return 'neutral';
}

/**
 * Phase 19 In-App Notification Center (/app/notifications).
 * Extends Phase 18 WorkspaceNotification without creating a duplicate system.
 */
export default function NotificationsPage() {
  useDocumentTitle('Notifications');
  const { showToast } = useToast();

  const [statusFilter, setStatusFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [busyId, setBusyId] = useState('');
  const [markingAll, setMarkingAll] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await notificationService.getNotifications({
        category: categoryFilter,
        status: statusFilter,
        page,
        limit: 20,
      });
      const data = response?.data || {};
      setNotifications(data.notifications || []);
      setUnreadCount(Number(data.unread_count || 0));
      if (data.pagination) {
        setPagination(data.pagination);
      } else {
        setPagination({
          page: 1,
          total_pages: 1,
          total: (data.notifications || []).length,
        });
      }
    } catch (err) {
      setError(err?.message || 'Unable to load notifications.');
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, statusFilter, page]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const handleToggleRead = async (item) => {
    setBusyId(item.id);
    try {
      if (item.is_read) {
        await notificationService.markAsUnread(item.id);
      } else {
        await notificationService.markAsRead(item.id);
      }
      await loadNotifications();
    } catch (err) {
      showToast({
        title: 'Action failed',
        description: err?.message || 'Could not update notification status.',
        variant: 'error',
      });
    } finally {
      setBusyId('');
    }
  };

  const handleArchive = async (item) => {
    setBusyId(item.id);
    try {
      await notificationService.archive(item.id);
      showToast({ title: 'Notification archived', variant: 'success' });
      await loadNotifications();
    } catch (err) {
      showToast({
        title: 'Archive failed',
        description: err?.message || 'Unable to archive notification.',
        variant: 'error',
      });
    } finally {
      setBusyId('');
    }
  };

  const handleDelete = async (item) => {
    setBusyId(item.id);
    try {
      await notificationService.deleteNotification(item.id);
      showToast({ title: 'Notification removed', variant: 'success' });
      await loadNotifications();
    } catch (err) {
      showToast({
        title: 'Delete failed',
        description: err?.message || 'Unable to delete notification.',
        variant: 'error',
      });
    } finally {
      setBusyId('');
    }
  };

  const handleMarkAllRead = async () => {
    setMarkingAll(true);
    try {
      await notificationService.markAllAsRead();
      showToast({ title: 'All notifications marked as read', variant: 'success' });
      await loadNotifications();
    } catch (err) {
      showToast({
        title: 'Action failed',
        description: err?.message || 'Unable to mark all as read.',
        variant: 'error',
      });
    } finally {
      setMarkingAll(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Breadcrumbs items={[{ label: 'Account' }, { label: 'Notifications' }]} />
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-2xl">
              Notifications
            </h1>
            {unreadCount > 0 && <Badge variant="primary">{unreadCount} unread</Badge>}
          </div>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Track security alerts, billing events, scheduled sends, follow-ups, and automation activity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={loadNotifications}
            disabled={loading}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Refresh
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={markingAll}
            disabled={unreadCount === 0 || markingAll}
            onClick={handleMarkAllRead}
            leftIcon={<CheckCheck className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Mark All Read
          </Button>
          <Button
            to="/app/settings/notifications"
            variant="primary"
            size="sm"
            leftIcon={<Settings className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Preferences
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="flex flex-col gap-3 pt-4 md:flex-row md:items-center md:justify-between">
          <div role="tablist" aria-label="Notification status filter" className="flex flex-wrap items-center gap-1">
            {STATUS_TABS.map((tab) => {
              const active = statusFilter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => {
                    setStatusFilter(tab.id);
                    setPage(1);
                  }}
                  className={cn(
                    'rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium transition-colors',
                    active
                      ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)]',
                  )}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <label className="flex items-center gap-2 text-xs text-[var(--color-text-secondary)]">
            <span>Category</span>
            <select
              aria-label="Filter notifications by category"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1.5 text-xs text-[var(--color-text-primary)]"
            >
              {CATEGORIES.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.label}
                </option>
              ))}
            </select>
          </label>
        </CardContent>
      </Card>

      {/* Notification List */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Activity Feed ({pagination.total || notifications.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-3">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : error ? (
            <ErrorState title="Unable to load notifications" description={error} onRetry={loadNotifications} />
          ) : notifications.length === 0 ? (
            <EmptyState
              icon={Bell}
              title="No notifications match this filter"
              description="Security alerts, billing updates, scheduled email events, and follow-up reminders will appear here."
            />
          ) : (
            <ul className="divide-y divide-[var(--color-border)]">
              {notifications.map((item) => (
                <li
                  key={item.id}
                  className={cn(
                    'flex flex-col gap-3 py-3.5 sm:flex-row sm:items-start sm:justify-between',
                    !item.is_read && !item.is_archived && 'rounded-[var(--radius-sm)] bg-[var(--color-primary-soft)]/25 px-3',
                  )}
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {item.is_mandatory && (
                        <ShieldAlert
                          className="h-3.5 w-3.5 shrink-0 text-amber-600"
                          strokeWidth={2}
                          aria-label="Mandatory security or billing notification"
                        />
                      )}
                      <p className="text-sm font-medium text-[var(--color-text-primary)]">
                        {item.title}
                      </p>
                      <Badge variant={severityBadge(item.severity)}>{item.category}</Badge>
                      {item.is_mandatory && <Badge variant="warning">Mandatory</Badge>}
                      {item.email_delivery_status && item.email_delivery_status !== 'not_requested' && (
                        <Badge variant="neutral">email: {item.email_delivery_status}</Badge>
                      )}
                    </div>
                    <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                      {item.message}
                    </p>
                    <p className="text-[11px] text-[var(--color-text-muted)]">
                      {formatTimestamp(item.created_at)}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-1">
                    {!item.is_archived && (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        disabled={busyId === item.id}
                        onClick={() => handleToggleRead(item)}
                        aria-label={item.is_read ? `Mark "${item.title}" unread` : `Mark "${item.title}" read`}
                      >
                        {item.is_read ? (
                          <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : (
                          <MailOpen className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        <span className="ml-1 text-xs">{item.is_read ? 'Unread' : 'Read'}</span>
                      </Button>
                    )}
                    {!item.is_archived && (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        disabled={busyId === item.id}
                        onClick={() => handleArchive(item)}
                        aria-label={`Archive "${item.title}"`}
                      >
                        <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    )}
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={busyId === item.id}
                      onClick={() => handleDelete(item)}
                      aria-label={`Delete "${item.title}"`}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {pagination.total_pages > 1 && (
            <div className="mt-4 flex items-center justify-between border-t border-[var(--color-border)] pt-3 text-xs">
              <span className="text-[var(--color-text-muted)]">
                Page {pagination.page} of {pagination.total_pages}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page >= pagination.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <p className="text-xs text-[var(--color-text-muted)]">
        Manage in-app and optional email notification channels in{' '}
        <Link to="/app/settings/notifications" className="text-[var(--color-primary-soft-text)] hover:underline">
          Notification Preferences
        </Link>
        . Critical security and billing alerts are always delivered.
      </p>
    </div>
  );
}
