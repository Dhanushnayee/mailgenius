import { useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CalendarClock,
  List,
  PenLine,
  RefreshCw,
  Search,
} from 'lucide-react';
import PageHeader from '@/components/layout/PageHeader';
import EmailSubNav from '@/components/email/EmailSubNav';
import ScheduledEmailList from '@/components/scheduling/ScheduledEmailList';
import ScheduledEmailDetail from '@/components/scheduling/ScheduledEmailDetail';
import ScheduleSendModal from '@/components/scheduling/ScheduleSendModal';
import { Badge, Button, Card, CardContent } from '@/components/ui';
import { useScheduledEmails } from '@/hooks/useScheduledEmails';
import { useUserProfile } from '@/hooks/useUserProfile';
import {
  HONEST_SCHEDULE_DISCLAIMER,
  SCHEDULED_STATUS_FILTER_OPTIONS,
} from '@/constants/phase18';

/**
 * Module A — Scheduled Emails Management Workspace (/app/email/scheduled & /app/scheduled).
 */
export default function ScheduledEmailsPage() {
  const { profile, preferences } = useUserProfile();
  const activeTimezone = profile?.timezone || preferences?.timezone || 'UTC';
  const {
    filters,
    setFilters,
    items,
    statusCounts,
    selectedId,
    selectedItem,
    loading,
    detailLoading,
    actionLoading,
    error,
    refresh,
    loadDetail,
    reschedule,
    updateItem,
    cancelItem,
    reconcileItem,
  } = useScheduledEmails();

  const [viewMode, setViewMode] = useState('list');
  const [rescheduleTarget, setRescheduleTarget] = useState(null);
  const [toastBanner, setToastBanner] = useState('');

  const pendingCount = (statusCounts.scheduled || 0) + (statusCounts.processing || 0);
  const attentionCount =
    (statusCounts.failed || 0) +
    (statusCounts.needs_reauthorization || 0) +
    (statusCounts.outcome_unknown || 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scheduled Emails"
        description="Manage timezone-aware emails queued for sending through your connected Gmail account."
        breadcrumbs={[{ label: 'Email Workspace' }, { label: 'Scheduled Emails' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={loading}
              onClick={() => refresh()}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>
            <Button
              to="/app/email/compose"
              size="sm"
              leftIcon={<PenLine className="h-3.5 w-3.5" />}
            >
              Compose & Schedule
            </Button>
          </div>
        }
      />

      <EmailSubNav activeSection="scheduled" />

      {/* Summary metrics strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Pending Queue</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)]">
              {pendingCount}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Accepted by Gmail</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-success-text)]">
              {statusCounts.sent || 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Needs Attention</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-warning-text)]">
              {attentionCount}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Cancelled</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-text-secondary)]">
              {statusCounts.cancelled || 0}
            </p>
          </CardContent>
        </Card>
      </div>

      {toastBanner && (
        <div
          role="status"
          className="flex items-center justify-between rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-3.5 py-2.5 text-xs text-[var(--color-success-text)]"
        >
          <span>{toastBanner}</span>
          <button
            type="button"
            onClick={() => setToastBanner('')}
            className="font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3.5 py-2.5 text-xs text-[var(--color-error-text)]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Filter bar + List/Calendar Toggle */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-3.5">
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[var(--color-text-muted)]" />
              <input
                type="search"
                aria-label="Search scheduled emails"
                placeholder="Search by subject or sender..."
                value={filters.search}
                onChange={(e) => setFilters((prev) => ({ ...prev, search: e.target.value }))}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] pl-8 pr-3 text-sm text-[var(--color-text-primary)]"
              />
            </div>
            <select
              aria-label="Filter by status"
              value={filters.status}
              onChange={(e) => setFilters((prev) => ({ ...prev, status: e.target.value }))}
              className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              {SCHEDULED_STATUS_FILTER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <input
              type="date"
              aria-label="Filter from date"
              value={filters.dateFrom}
              onChange={(e) => setFilters((prev) => ({ ...prev, dateFrom: e.target.value }))}
              className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs text-[var(--color-text-primary)]"
            />
            <input
              type="date"
              aria-label="Filter to date"
              value={filters.dateTo}
              onChange={(e) => setFilters((prev) => ({ ...prev, dateTo: e.target.value }))}
              className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs text-[var(--color-text-primary)]"
            />
          </div>

          <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-0.5">
            <Button
              type="button"
              size="xs"
              variant={viewMode === 'list' ? 'primary' : 'ghost'}
              onClick={() => setViewMode('list')}
              leftIcon={<List className="h-3.5 w-3.5" />}
            >
              List
            </Button>
            <Button
              type="button"
              size="xs"
              variant={viewMode === 'calendar' ? 'primary' : 'ghost'}
              onClick={() => setViewMode('calendar')}
              leftIcon={<Calendar className="h-3.5 w-3.5" />}
            >
              Calendar
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Main split layout */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5">
          {loading ? (
            <Card>
              <CardContent className="p-6 text-center text-sm text-[var(--color-text-muted)]">
                Loading scheduled emails...
              </CardContent>
            </Card>
          ) : (
            <ScheduledEmailList
              items={items}
              viewMode={viewMode}
              selectedId={selectedId}
              onSelect={loadDetail}
            />
          )}
        </div>
        <div className="lg:col-span-7">
          <ScheduledEmailDetail
            item={selectedItem}
            loading={detailLoading}
            actionLoading={actionLoading}
            onOpenReschedule={(target) => setRescheduleTarget(target)}
            onSaveEdit={async (id, payload) => {
              await updateItem(id, payload);
              setToastBanner('Scheduled email updated.');
            }}
            onCancel={async (id, reason) => {
              await cancelItem(id, reason);
              setToastBanner('Scheduled email cancelled.');
            }}
            onReconcile={async (id) => {
              await reconcileItem(id);
              setToastBanner('Read-only status reconciliation finished.');
            }}
          />
        </div>
      </div>

      {/* Honest worker & acceptance disclosure */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-2.5 text-xs text-[var(--color-text-secondary)]">
        <span className="flex items-center gap-2">
          <CalendarClock className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]" />
          {HONEST_SCHEDULE_DISCLAIMER}
        </span>
        <Badge variant="neutral">Default timezone: {activeTimezone}</Badge>
      </div>

      <ScheduleSendModal
        open={Boolean(rescheduleTarget)}
        onClose={() => setRescheduleTarget(null)}
        mode="reschedule"
        existingScheduledId={rescheduleTarget?.id}
        initialDate={rescheduleTarget?.local_date || ''}
        initialTime={rescheduleTarget?.local_time || ''}
        defaultTimezone={rescheduleTarget?.timezone || activeTimezone}
        onRescheduleSubmit={reschedule}
        onScheduled={() => setToastBanner('Scheduled email rescheduled successfully.')}
      />
    </div>
  );
}
