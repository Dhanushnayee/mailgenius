import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  CreditCard,
  FileSearch,
  HeartPulse,
  LayoutDashboard,
  RefreshCw,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import { adminService } from '@/services/adminService';
import { FeatureBarChart } from '@/components/analytics/AnalyticsCharts';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Dialog,
  EmptyState,
  ErrorState,
  Input,
  Skeleton,
} from '@/components/ui';
import { cn } from '@/utils/cn';

const ADMIN_TABS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'users', label: 'Users', icon: Users },
  { id: 'subscriptions', label: 'Subscriptions & Plans', icon: CreditCard },
  { id: 'usage', label: 'Usage Analytics', icon: BarChart3 },
  { id: 'audit', label: 'Audit Logs', icon: FileSearch },
  { id: 'health', label: 'System Health', icon: HeartPulse },
];

const USER_ROLES = ['individual', 'student', 'corporate', 'business', 'admin'];

function healthBadgeVariant(status) {
  switch (status) {
    case 'healthy':
    case 'configured':
      return 'success';
    case 'degraded':
    case 'partially_configured':
    case 'not_configured':
    case 'unknown':
      return 'warning';
    case 'unhealthy':
      return 'danger';
    default:
      return 'neutral';
  }
}

function formatDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Phase 19 Platform Admin Dashboard (/admin).
 * Covers platform overview, user governance, subscription & plan administration,
 * operational usage analytics, read-only audit monitoring, and truthful system health.
 */
export default function AdminDashboardPage({ initialTab = 'overview' }) {
  useDocumentTitle('Admin Dashboard');
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState(initialTab);
  const [preset, setPreset] = useState('30d');

  // Overview state
  const [overview, setOverview] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState('');

  // Users state
  const [usersData, setUsersData] = useState({ items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
  const [usersLoading, setUsersLoading] = useState(false);
  const [userSearch, setUserSearch] = useState('');
  const [userRoleFilter, setUserRoleFilter] = useState('');
  const [userStatusFilter, setUserStatusFilter] = useState('');
  const [userPage, setUserPage] = useState(1);
  const [selectedUserDetail, setSelectedUserDetail] = useState(null);

  // Governance modal state
  const [actionModal, setActionModal] = useState(null); // { type: 'suspend' | 'reactivate' | 'role', user }
  const [actionReason, setActionReason] = useState('');
  const [actionRole, setActionRole] = useState('individual');
  const [actionSubmitting, setActionSubmitting] = useState(false);
  const closeActionModal = useCallback(() => setActionModal(null), []);
  const closeEditingPlan = useCallback(() => setEditingPlan(null), []);

  // Subscriptions & Plans state
  const [subsData, setSubsData] = useState({ items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
  const [adminPlans, setAdminPlans] = useState([]);
  const [subsLoading, setSubsLoading] = useState(false);
  const [editingPlan, setEditingPlan] = useState(null);
  const [planPrice, setPlanPrice] = useState('');
  const [planDailyLimit, setPlanDailyLimit] = useState('');
  const [planMonthlyLimit, setPlanMonthlyLimit] = useState('');
  const [planActive, setPlanActive] = useState(true);
  const [savingPlan, setSavingPlan] = useState(false);

  // Usage state
  const [usageData, setUsageData] = useState(null);
  const [usageLoading, setUsageLoading] = useState(false);

  // Audit state
  const [auditData, setAuditData] = useState({ items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditSearch, setAuditSearch] = useState('');
  const [auditAction, setAuditAction] = useState('');
  const [auditPage, setAuditPage] = useState(1);

  // Health state
  const [healthData, setHealthData] = useState(null);
  const [healthLoading, setHealthLoading] = useState(false);

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError('');
    try {
      const res = await adminService.getDashboard({ preset });
      setOverview(res?.data || null);
    } catch (err) {
      setOverviewError(err?.message || 'Unable to load platform overview.');
    } finally {
      setOverviewLoading(false);
    }
  }, [preset]);

  const loadUsers = useCallback(async () => {
    setUsersLoading(true);
    try {
      const res = await adminService.getUsers({
        search: userSearch,
        role: userRoleFilter,
        status: userStatusFilter,
        page: userPage,
        pageSize: 15,
      });
      setUsersData(res?.data || { items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
    } catch (err) {
      showToast({ title: 'Could not load users', description: err?.message, variant: 'error' });
    } finally {
      setUsersLoading(false);
    }
  }, [userSearch, userRoleFilter, userStatusFilter, userPage, showToast]);

  const loadSubscriptionsAndPlans = useCallback(async () => {
    setSubsLoading(true);
    try {
      const [subsRes, plansRes] = await Promise.all([
        adminService.getSubscriptions({ page: 1, pageSize: 25 }),
        adminService.getPlans(),
      ]);
      setSubsData(subsRes?.data || { items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
      setAdminPlans(plansRes?.data?.plans || []);
    } catch (err) {
      showToast({ title: 'Could not load subscriptions', description: err?.message, variant: 'error' });
    } finally {
      setSubsLoading(false);
    }
  }, [showToast]);

  const loadUsage = useCallback(async () => {
    setUsageLoading(true);
    try {
      const res = await adminService.getUsage({ preset });
      setUsageData(res?.data || null);
    } catch (err) {
      showToast({ title: 'Could not load usage analytics', description: err?.message, variant: 'error' });
    } finally {
      setUsageLoading(false);
    }
  }, [preset, showToast]);

  const loadAuditLogs = useCallback(async () => {
    setAuditLoading(true);
    try {
      const res = await adminService.getAuditLogs({
        search: auditSearch,
        action: auditAction,
        page: auditPage,
        pageSize: 25,
      });
      setAuditData(res?.data || { items: [], pagination: { page: 1, total_pages: 1, total: 0 } });
    } catch (err) {
      showToast({ title: 'Could not load audit logs', description: err?.message, variant: 'error' });
    } finally {
      setAuditLoading(false);
    }
  }, [auditSearch, auditAction, auditPage, showToast]);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const res = await adminService.getSystemHealth();
      setHealthData(res?.data || null);
    } catch (err) {
      showToast({ title: 'Could not load system health', description: err?.message, variant: 'error' });
    } finally {
      setHealthLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    if (activeTab === 'overview') loadOverview();
    if (activeTab === 'users') loadUsers();
    if (activeTab === 'subscriptions') loadSubscriptionsAndPlans();
    if (activeTab === 'usage') loadUsage();
    if (activeTab === 'audit') loadAuditLogs();
    if (activeTab === 'health') loadHealth();
  }, [activeTab, loadOverview, loadUsers, loadSubscriptionsAndPlans, loadUsage, loadAuditLogs, loadHealth]);

  const openInspectUser = async (userId) => {
    try {
      const res = await adminService.getUserDetail(userId);
      setSelectedUserDetail(res?.data || null);
    } catch (err) {
      showToast({ title: 'Could not load user detail', description: err?.message, variant: 'error' });
    }
  };

  const openGovernanceModal = (type, user) => {
    setActionModal({ type, user });
    setActionReason('');
    setActionRole(user.role || 'individual');
  };

  const handleConfirmGovernanceAction = async () => {
    if (!actionModal) return;
    setActionSubmitting(true);
    try {
      const { type, user } = actionModal;
      if (type === 'suspend') {
        await adminService.suspendUser(user.id, {
          reason: actionReason.trim(),
          confirmed: true,
        });
        showToast({
          title: 'Account suspended',
          description: `${user.email} has been suspended without deleting data.`,
          variant: 'success',
        });
      } else if (type === 'reactivate') {
        await adminService.reactivateUser(user.id, { reason: actionReason.trim() });
        showToast({
          title: 'Account reactivated',
          description: `${user.email} can now sign in again.`,
          variant: 'success',
        });
      } else if (type === 'role') {
        await adminService.changeUserRole(user.id, {
          role: actionRole,
          reason: actionReason.trim(),
          confirmed: true,
        });
        showToast({
          title: 'Role updated',
          description: `${user.email} is now '${actionRole}'.`,
          variant: 'success',
        });
      }
      setActionModal(null);
      await loadUsers();
      if (selectedUserDetail?.user?.id === user.id) {
        await openInspectUser(user.id);
      }
    } catch (err) {
      showToast({
        title: 'Governance action rejected',
        description: err?.message || 'Action blocked by backend safety policy.',
        variant: 'error',
      });
    } finally {
      setActionSubmitting(false);
    }
  };

  const openEditPlan = (plan) => {
    setEditingPlan(plan);
    setPlanPrice(String(plan.price_amount ?? '0.00'));
    setPlanDailyLimit(String(plan.limits?.ai_daily_requests ?? 25));
    setPlanMonthlyLimit(String(plan.limits?.ai_monthly_requests ?? 200));
    setPlanActive(Boolean(plan.is_active));
  };

  const handleSavePlan = async () => {
    if (!editingPlan) return;
    setSavingPlan(true);
    try {
      await adminService.updatePlan(editingPlan.id, {
        price_amount: planPrice,
        is_active: planActive,
        limits: {
          ...(editingPlan.limits || {}),
          ai_daily_requests: Number(planDailyLimit) || 0,
          ai_monthly_requests: Number(planMonthlyLimit) || 0,
        },
      });
      showToast({
        title: 'Plan configuration saved',
        description: `Updated ${editingPlan.name} and recorded an audit entry.`,
        variant: 'success',
      });
      setEditingPlan(null);
      await loadSubscriptionsAndPlans();
    } catch (err) {
      showToast({
        title: 'Plan update failed',
        description: err?.message || 'Unable to save plan changes.',
        variant: 'error',
      });
    } finally {
      setSavingPlan(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-2xl">
            Platform Administration
          </h1>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Monitor operational health, manage user accounts, administer subscription plans, and review audit logs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {(activeTab === 'overview' || activeTab === 'usage') && (
            <select
              aria-label="Admin reporting period"
              value={preset}
              onChange={(e) => setPreset(e.target.value)}
              className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1.5 text-xs text-[var(--color-text-primary)]"
            >
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
              <option value="this_month">This month</option>
            </select>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              if (activeTab === 'overview') loadOverview();
              if (activeTab === 'users') loadUsers();
              if (activeTab === 'subscriptions') loadSubscriptionsAndPlans();
              if (activeTab === 'usage') loadUsage();
              if (activeTab === 'audit') loadAuditLogs();
              if (activeTab === 'health') loadHealth();
            }}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Refresh
          </Button>
        </div>
      </div>

      {/* Section Tabs */}
      <nav aria-label="Admin sections" className="overflow-x-auto">
        <div role="tablist" className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          {ADMIN_TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  active
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* TAB 1: OVERVIEW */}
      {activeTab === 'overview' && (
        <div className="space-y-5">
          {overviewLoading && !overview ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Skeleton className="h-28 w-full" />
              <Skeleton className="h-28 w-full" />
              <Skeleton className="h-28 w-full" />
              <Skeleton className="h-28 w-full" />
            </div>
          ) : overviewError && !overview ? (
            <ErrorState title="Could not load admin overview" description={overviewError} onRetry={loadOverview} />
          ) : overview ? (
            <>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  { label: 'Total Users', value: overview.users?.total ?? 0 },
                  { label: 'Active Users (30d)', value: overview.users?.active_last_30d ?? 0 },
                  { label: 'Verified Accounts', value: overview.users?.verified ?? 0 },
                  { label: 'Suspended Accounts', value: overview.users?.suspended ?? 0 },
                  { label: 'Active Paid Subscriptions', value: overview.subscriptions?.paid_active ?? 0 },
                  {
                    label: 'Verified Revenue (Period)',
                    value: `$${Number(overview.subscriptions?.verified_revenue_period || 0).toFixed(2)}`,
                  },
                  { label: 'AI Requests (Period)', value: overview.platform_activity?.ai_requests ?? 0 },
                  { label: 'Accepted Gmail Sends', value: overview.platform_activity?.emails_accepted_by_gmail ?? 0 },
                ].map((kpi) => (
                  <div
                    key={kpi.label}
                    className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <dt className="text-xs text-[var(--color-text-muted)]">{kpi.label}</dt>
                    <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                      {typeof kpi.value === 'number' ? kpi.value.toLocaleString() : kpi.value}
                    </dd>
                  </div>
                ))}
              </dl>

              <div className="grid gap-5 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle as="h2">Operational Activity & Failures</CardTitle>
                    <CardDescription>Verified counts across email sending, scheduling, and automation.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    <div className="flex justify-between py-1">
                      <span className="text-[var(--color-text-secondary)]">AI Failed Requests</span>
                      <span className="font-medium tabular-nums">{overview.platform_activity?.ai_failed ?? 0}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-[var(--color-text-secondary)]">Email Send Failures</span>
                      <span className="font-medium tabular-nums">{overview.platform_activity?.email_send_failures ?? 0}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-[var(--color-text-secondary)]">Scheduled Email Failures</span>
                      <span className="font-medium tabular-nums">{overview.platform_activity?.scheduled_email_failures ?? 0}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-[var(--color-text-secondary)]">Automation Executions / Failures</span>
                      <span className="font-medium tabular-nums">
                        {overview.platform_activity?.automation_executions ?? 0} /{' '}
                        {overview.platform_activity?.automation_failures ?? 0}
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-[var(--color-text-secondary)]">Active Gmail Connections</span>
                      <span className="font-medium tabular-nums">{overview.platform_activity?.active_gmail_connections ?? 0}</span>
                    </div>
                    <div className="flex items-center justify-between pt-2">
                      <span className="text-[var(--color-text-secondary)]">System Health Summary</span>
                      <Badge variant={healthBadgeVariant(overview.health_summary)}>
                        {overview.health_summary || 'unknown'}
                      </Badge>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle as="h2">Plan Distribution</CardTitle>
                    <CardDescription>Active non-terminal subscriptions by plan.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <FeatureBarChart
                      items={(overview.subscriptions?.plan_distribution || []).map((row) => ({
                        key: row.plan_code,
                        label: row.plan_name,
                        value: row.count,
                      }))}
                      emptyText="All users are currently on default Free tier entitlements."
                      valueLabel="users"
                    />
                  </CardContent>
                </Card>
              </div>
            </>
          ) : null}
        </div>
      )}

      {/* TAB 2: USERS */}
      {activeTab === 'users' && (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-3 pt-4 sm:grid-cols-4">
              <Input
                label="Search email or name"
                placeholder="Search users..."
                value={userSearch}
                onChange={(e) => {
                  setUserSearch(e.target.value);
                  setUserPage(1);
                }}
              />
              <label className="space-y-1 text-xs">
                <span className="font-medium text-[var(--color-text-secondary)]">Role</span>
                <select
                  aria-label="Filter users by role"
                  value={userRoleFilter}
                  onChange={(e) => {
                    setUserRoleFilter(e.target.value);
                    setUserPage(1);
                  }}
                  className="w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-2 text-xs"
                >
                  <option value="">All roles</option>
                  {USER_ROLES.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-1 text-xs">
                <span className="font-medium text-[var(--color-text-secondary)]">Account status</span>
                <select
                  aria-label="Filter users by status"
                  value={userStatusFilter}
                  onChange={(e) => {
                    setUserStatusFilter(e.target.value);
                    setUserPage(1);
                  }}
                  className="w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-2 text-xs"
                >
                  <option value="">All statuses</option>
                  <option value="active">Active</option>
                  <option value="suspended">Suspended</option>
                  <option value="inactive">Inactive</option>
                </select>
              </label>
              <div className="flex items-end">
                <Button type="button" size="sm" variant="outline" onClick={loadUsers}>
                  Apply Filters
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle as="h2">User Directory ({usersData.pagination?.total ?? 0})</CardTitle>
              <CardDescription>
                Suspending an account revokes active sessions while preserving user data. Self-lockout and last-admin demotion are blocked server-side.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {usersLoading ? (
                <Skeleton className="h-44 w-full" />
              ) : usersData.items.length === 0 ? (
                <EmptyState compact icon={Users} title="No users found" description="Try adjusting your search or filter criteria." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-3 font-medium">User</th>
                        <th className="py-2 pr-3 font-medium">Role</th>
                        <th className="py-2 pr-3 font-medium">Status</th>
                        <th className="py-2 pr-3 font-medium">Plan</th>
                        <th className="py-2 text-right font-medium">Governance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--color-border)]">
                      {usersData.items.map((u) => {
                        const isSuspended = Boolean(u.suspended_at) && !u.is_active;
                        return (
                          <tr key={u.id}>
                            <td className="py-2.5 pr-3">
                              <p className="font-medium text-[var(--color-text-primary)]">{u.full_name || u.email}</p>
                              <p className="text-[11px] text-[var(--color-text-muted)]">{u.email}</p>
                            </td>
                            <td className="py-2.5 pr-3">
                              <Badge variant={u.role === 'admin' ? 'primary' : 'neutral'}>{u.role}</Badge>
                            </td>
                            <td className="py-2.5 pr-3">
                              <Badge variant={isSuspended ? 'danger' : u.is_active ? 'success' : 'warning'}>
                                {isSuspended ? 'suspended' : u.account_status}
                              </Badge>
                            </td>
                            <td className="py-2.5 pr-3 text-[var(--color-text-secondary)]">
                              {u.subscription_plan_name}
                            </td>
                            <td className="py-2.5 text-right">
                              <div className="inline-flex items-center gap-1">
                                <Button size="sm" variant="ghost" onClick={() => openInspectUser(u.id)}>
                                  Inspect
                                </Button>
                                <Button size="sm" variant="ghost" onClick={() => openGovernanceModal('role', u)}>
                                  Role
                                </Button>
                                {isSuspended ? (
                                  <Button size="sm" variant="outline" onClick={() => openGovernanceModal('reactivate', u)}>
                                    Reactivate
                                  </Button>
                                ) : (
                                  <Button size="sm" variant="outline" onClick={() => openGovernanceModal('suspend', u)}>
                                    Suspend
                                  </Button>
                                )}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {selectedUserDetail && (
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle as="h2">Account Detail: {selectedUserDetail.user?.email}</CardTitle>
                  <CardDescription>Verified usage counts and subscription state.</CardDescription>
                </div>
                <Button size="sm" variant="ghost" onClick={() => setSelectedUserDetail(null)}>
                  Close
                </Button>
              </CardHeader>
              <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
                <div>
                  <p className="text-[var(--color-text-muted)]">AI Requests Total</p>
                  <p className="font-semibold">{selectedUserDetail.usage_summary?.ai_requests_total ?? 0}</p>
                </div>
                <div>
                  <p className="text-[var(--color-text-muted)]">Accepted Gmail Sends</p>
                  <p className="font-semibold">{selectedUserDetail.usage_summary?.emails_accepted_by_gmail ?? 0}</p>
                </div>
                <div>
                  <p className="text-[var(--color-text-muted)]">Active Automations</p>
                  <p className="font-semibold">{selectedUserDetail.usage_summary?.active_automations ?? 0}</p>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {/* TAB 3: SUBSCRIPTIONS & PLANS */}
      {activeTab === 'subscriptions' && (
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle as="h2">Configurable Subscription Plans</CardTitle>
              <CardDescription>
                Update plan pricing, active visibility, and AI quota limits dynamically without code deployments.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {subsLoading ? (
                <Skeleton className="h-36 w-full" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-3 font-medium">Plan</th>
                        <th className="py-2 pr-3 font-medium">Price</th>
                        <th className="py-2 pr-3 font-medium">Daily / Monthly AI</th>
                        <th className="py-2 pr-3 font-medium">Status</th>
                        <th className="py-2 text-right font-medium">Configure</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--color-border)]">
                      {adminPlans.map((plan) => (
                        <tr key={plan.id}>
                          <td className="py-2.5 pr-3 font-medium text-[var(--color-text-primary)]">
                            {plan.name}{' '}
                            <span className="font-code text-[11px] text-[var(--color-text-muted)]">({plan.code})</span>
                          </td>
                          <td className="py-2.5 pr-3 tabular-nums">
                            {plan.currency} {plan.price_amount} / {plan.billing_interval}
                          </td>
                          <td className="py-2.5 pr-3 tabular-nums">
                            {plan.limits?.ai_daily_requests ?? 0} / {plan.limits?.ai_monthly_requests ?? 0}
                          </td>
                          <td className="py-2.5 pr-3">
                            <Badge variant={plan.is_active ? 'success' : 'neutral'}>
                              {plan.is_active ? 'active' : 'inactive'}
                            </Badge>
                          </td>
                          <td className="py-2.5 text-right">
                            <Button size="sm" variant="outline" onClick={() => openEditPlan(plan)}>
                              Edit Plan
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle as="h2">User Subscriptions ({subsData.pagination?.total ?? 0})</CardTitle>
            </CardHeader>
            <CardContent>
              {subsData.items.length === 0 ? (
                <EmptyState compact icon={CreditCard} title="No subscription records" description="Paid and upgraded user subscriptions will appear here." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-3 font-medium">User</th>
                        <th className="py-2 pr-3 font-medium">Plan</th>
                        <th className="py-2 pr-3 font-medium">Status</th>
                        <th className="py-2 pr-3 font-medium">Provider</th>
                        <th className="py-2 font-medium">Period End</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--color-border)]">
                      {subsData.items.map((sub) => (
                        <tr key={sub.id}>
                          <td className="py-2.5 pr-3 text-[var(--color-text-primary)]">{sub.user_email}</td>
                          <td className="py-2.5 pr-3">{sub.plan_name}</td>
                          <td className="py-2.5 pr-3">
                            <Badge variant={sub.status === 'active' ? 'success' : 'warning'}>{sub.status}</Badge>
                          </td>
                          <td className="py-2.5 pr-3 text-[var(--color-text-secondary)]">{sub.provider}</td>
                          <td className="py-2.5 text-[var(--color-text-secondary)]">{formatDateTime(sub.current_period_end)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* TAB 4: USAGE ANALYTICS */}
      {activeTab === 'usage' && (
        <div className="space-y-5">
          {usageLoading && !usageData ? (
            <Skeleton className="h-56 w-full" />
          ) : usageData ? (
            <div className="grid gap-5 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle as="h2">Platform AI Usage by Feature</CardTitle>
                </CardHeader>
                <CardContent>
                  <FeatureBarChart
                    items={(usageData.ai_by_feature || []).map((row) => ({
                      key: row.feature,
                      label: row.feature.replaceAll('_', ' '),
                      value: row.requests,
                      sublabel: row.tokens != null ? `${Number(row.tokens).toLocaleString()} tokens` : undefined,
                    }))}
                    emptyText="No AI usage in this reporting window."
                    valueLabel="requests"
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle as="h2">Operational Breakdown</CardTitle>
                  <CardDescription>Aggregated statuses across sending, scheduling, automation, and payments.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {[
                    { title: 'Email Send Attempts', data: usageData.email_sending },
                    { title: 'Scheduled Emails', data: usageData.scheduled_emails },
                    { title: 'Automation Executions', data: usageData.automation_executions },
                    { title: 'Payment Transactions', data: usageData.payment_transactions },
                  ].map((section) => (
                    <div key={section.title} className="rounded-[var(--radius-sm)] border border-[var(--color-border)] p-3">
                      <p className="mb-1.5 font-medium text-[var(--color-text-primary)]">{section.title}</p>
                      {section.data && Object.keys(section.data).length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {Object.entries(section.data).map(([k, v]) => (
                            <Badge key={k} variant="neutral">
                              {k}: {v}
                            </Badge>
                          ))}
                        </div>
                      ) : (
                        <p className="text-[var(--color-text-muted)]">No events recorded.</p>
                      )}
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          ) : null}
        </div>
      )}

      {/* TAB 5: AUDIT LOGS */}
      {activeTab === 'audit' && (
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
            <p>
              <strong>Read-only audit log:</strong> Security, governance, and billing events are
              append-only and cannot be edited or deleted from the admin UI. Sensitive secrets and
              tokens are automatically redacted.
            </p>
          </div>

          <Card>
            <CardContent className="grid gap-3 pt-4 sm:grid-cols-3">
              <Input
                label="Search actor or action"
                placeholder="Filter audit events..."
                value={auditSearch}
                onChange={(e) => {
                  setAuditSearch(e.target.value);
                  setAuditPage(1);
                }}
              />
              <Input
                label="Exact action code"
                placeholder="e.g. admin_user_suspended"
                value={auditAction}
                onChange={(e) => {
                  setAuditAction(e.target.value);
                  setAuditPage(1);
                }}
              />
              <div className="flex items-end">
                <Button type="button" size="sm" variant="outline" onClick={loadAuditLogs}>
                  Search Logs
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle as="h2">Audit Trail ({auditData.pagination?.total ?? 0})</CardTitle>
            </CardHeader>
            <CardContent>
              {auditLoading ? (
                <Skeleton className="h-44 w-full" />
              ) : auditData.items.length === 0 ? (
                <EmptyState compact icon={FileSearch} title="No audit events match this query" description="Adjust your filters to view platform activity." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-3 font-medium">Timestamp</th>
                        <th className="py-2 pr-3 font-medium">Actor</th>
                        <th className="py-2 pr-3 font-medium">Action</th>
                        <th className="py-2 font-medium">IP / Metadata</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--color-border)]">
                      {auditData.items.map((row) => (
                        <tr key={row.id}>
                          <td className="py-2 pr-3 whitespace-nowrap text-[var(--color-text-secondary)]">
                            {formatDateTime(row.created_at)}
                          </td>
                          <td className="py-2 pr-3 text-[var(--color-text-primary)]">
                            {row.actor_email || row.user_id_snapshot}
                          </td>
                          <td className="font-code py-2 pr-3 text-[var(--color-text-primary)]">
                            {row.action}
                          </td>
                          <td className="font-code py-2 text-[11px] text-[var(--color-text-muted)]">
                            {row.ip_address || '—'} · {JSON.stringify(row.metadata || {})}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* TAB 6: SYSTEM HEALTH */}
      {activeTab === 'health' && (
        <div className="space-y-4">
          {healthLoading && !healthData ? (
            <Skeleton className="h-48 w-full" />
          ) : healthData ? (
            <>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div className="flex items-center gap-2">
                    <HeartPulse className="h-4 w-4 text-[var(--color-primary)]" aria-hidden="true" />
                    <div>
                      <CardTitle as="h2">Platform Component Health</CardTitle>
                      <CardDescription>
                        Truthful runtime & configuration visibility — never exposes raw API keys or secrets.
                      </CardDescription>
                    </div>
                  </div>
                  <Badge variant={healthBadgeVariant(healthData.overall_status)}>
                    {healthData.overall_status}
                  </Badge>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-2">
                  {(healthData.components || []).map((comp) => (
                    <div
                      key={comp.key}
                      className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-sm font-medium text-[var(--color-text-primary)]">
                          <Activity className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
                          {comp.label}
                        </span>
                        <Badge variant={healthBadgeVariant(comp.status)}>{comp.status}</Badge>
                      </div>
                      <p className="mt-1.5 text-xs text-[var(--color-text-secondary)]">{comp.detail}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </>
          ) : null}
        </div>
      )}

      {/* User Governance Confirmation Dialog */}
      <Dialog
        open={Boolean(actionModal)}
        onClose={closeActionModal}
        onConfirm={handleConfirmGovernanceAction}
        title={
          actionModal?.type === 'suspend'
            ? `Suspend ${actionModal.user.email}?`
            : actionModal?.type === 'reactivate'
              ? `Reactivate ${actionModal.user.email}?`
              : `Change role for ${actionModal?.user?.email || ''}`
        }
        description={
          actionModal?.type === 'suspend'
            ? 'Suspension blocks login and revokes active tokens without deleting any user data. This action is audited.'
            : actionModal?.type === 'reactivate'
              ? 'Reactivating restores account login access. This action is audited.'
              : 'Updating role permissions takes effect immediately and is recorded in the immutable audit log.'
        }
        confirmLabel="Confirm Action"
        cancelLabel="Cancel"
        intent={actionModal?.type === 'suspend' ? 'destructive' : 'primary'}
        loading={actionSubmitting}
      >
        <div className="space-y-3">
          {actionModal?.type === 'role' && (
            <label className="block space-y-1 text-xs">
              <span className="font-medium text-[var(--color-text-secondary)]">New Role</span>
              <select
                aria-label="Select new user role"
                value={actionRole}
                onChange={(e) => setActionRole(e.target.value)}
                className="w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-2 text-xs"
              >
                {USER_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Input
            label={actionModal?.type === 'suspend' ? 'Suspension reason (required, min 5 chars)' : 'Audit reason'}
            placeholder="Document why this administrative action is being taken..."
            value={actionReason}
            onChange={(e) => setActionReason(e.target.value)}
          />
        </div>
      </Dialog>

      {/* Admin Plan Configuration Dialog */}
      <Dialog
        open={Boolean(editingPlan)}
        onClose={closeEditingPlan}
        onConfirm={handleSavePlan}
        title={`Configure ${editingPlan?.name || 'Plan'}`}
        description="Changes update database-backed entitlements immediately and are written to the audit log."
        confirmLabel="Save Plan"
        cancelLabel="Cancel"
        intent="primary"
        loading={savingPlan}
      >
        <div className="space-y-3">
          <Input
            label="Price amount"
            type="number"
            step="0.01"
            value={planPrice}
            onChange={(e) => setPlanPrice(e.target.value)}
          />
          <Input
            label="Daily AI requests limit"
            type="number"
            value={planDailyLimit}
            onChange={(e) => setPlanDailyLimit(e.target.value)}
          />
          <Input
            label="Monthly AI requests limit"
            type="number"
            value={planMonthlyLimit}
            onChange={(e) => setPlanMonthlyLimit(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-[var(--color-text-primary)]">
            <input
              type="checkbox"
              checked={planActive}
              onChange={(e) => setPlanActive(e.target.checked)}
            />
            Plan active for selection
          </label>
        </div>
      </Dialog>
    </div>
  );
}
