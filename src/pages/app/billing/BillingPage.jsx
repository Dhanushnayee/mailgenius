import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  CreditCard,
  Download,
  ExternalLink,
  FileText,
  History,
  Info,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import { billingService } from '@/services/billingService';
import { QuotaProgressBar } from '@/components/analytics/AnalyticsCharts';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Dialog,
  EmptyState,
  ErrorState,
  Input,
  Skeleton,
} from '@/components/ui';

function formatMoney(amount, currency = 'USD') {
  const num = Number(amount ?? 0);
  if (Number.isNaN(num)) return `${currency} 0.00`;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: currency || 'USD',
  }).format(num);
}

function formatDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}

function statusBadgeVariant(status) {
  switch (status) {
    case 'active':
    case 'trialing':
    case 'paid':
    case 'succeeded':
    case 'free_default':
      return 'success';
    case 'past_due':
    case 'pending_payment':
    case 'pending':
      return 'warning';
    case 'cancelled':
    case 'expired':
    case 'failed':
      return 'danger';
    default:
      return 'neutral';
  }
}

function triggerTextDownload(text, filename) {
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8;' });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(url);
}

/**
 * Phase 19 Subscription & Billing Management Page (/app/billing, /app/subscription).
 */
export default function BillingPage() {
  useDocumentTitle('Billing & Subscription');
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [current, setCurrent] = useState(null);
  const [plans, setPlans] = useState([]);
  const [events, setEvents] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [invoices, setInvoices] = useState([]);

  const [busyPlan, setBusyPlan] = useState('');
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [cancelAtPeriodEnd, setCancelAtPeriodEnd] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [resuming, setResuming] = useState(false);
  const closeCancelDialog = useCallback(() => setCancelOpen(false), []);

  const loadBilling = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [currRes, plansRes, histRes, txRes, invRes] = await Promise.all([
        billingService.getCurrentSubscription(),
        billingService.getPlans(),
        billingService.getHistory().catch(() => ({ data: { events: [] } })),
        billingService.getTransactions().catch(() => ({ data: { transactions: [] } })),
        billingService.getInvoices().catch(() => ({ data: { invoices: [] } })),
      ]);
      setCurrent(currRes?.data || null);
      setPlans(plansRes?.data?.plans || []);
      setEvents(histRes?.data?.events || []);
      setTransactions(txRes?.data?.transactions || []);
      setInvoices(invRes?.data?.invoices || []);
    } catch (err) {
      setError(err?.message || 'Unable to load billing and subscription details.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBilling();
  }, [loadBilling]);

  const subscription = current?.subscription;
  const entitlements = current?.entitlements;
  const usage = current?.usage;
  const provider = current?.payment_provider;

  const handlePlanSelect = async (plan) => {
    setBusyPlan(plan.code);
    try {
      const currentPrice = Number(subscription?.plan?.price_amount ?? 0);
      const targetPrice = Number(plan.price_amount ?? 0);
      const isDowngrade = subscription && targetPrice < currentPrice;

      if (isDowngrade) {
        const res = await billingService.changePlan({ planCode: plan.code });
        showToast({
          title: 'Plan change scheduled',
          description: res?.data?.message || `Scheduled switch to ${plan.name}. Your existing data is preserved.`,
          variant: 'success',
        });
        await loadBilling();
        return;
      }

      const res = await billingService.initiateCheckout({ planCode: plan.code });
      const data = res?.data || {};
      if (data.checkout_url) {
        window.location.assign(data.checkout_url);
        return;
      }
      showToast({
        title: `${plan.name} updated`,
        description: res?.message || 'Subscription updated.',
        variant: 'success',
      });
      await loadBilling();
    } catch (err) {
      showToast({
        title: 'Checkout unavailable',
        description:
          err?.message ||
          'Paid checkout requires configured payment provider credentials. No subscription was changed.',
        variant: 'error',
      });
    } finally {
      setBusyPlan('');
    }
  };

  const handleConfirmCancel = async () => {
    setCancelling(true);
    try {
      await billingService.cancelSubscription({
        atPeriodEnd: cancelAtPeriodEnd,
        reason: cancelReason.trim(),
        confirmed: true,
      });
      setCancelOpen(false);
      setCancelReason('');
      showToast({
        title: 'Subscription cancellation recorded',
        description: cancelAtPeriodEnd
          ? 'Your plan remains active through the end of the current billing period.'
          : 'Your subscription has been cancelled and moved to Free plan limits.',
        variant: 'success',
      });
      await loadBilling();
    } catch (err) {
      showToast({
        title: 'Cancellation failed',
        description: err?.message || 'Unable to cancel subscription right now.',
        variant: 'error',
      });
    } finally {
      setCancelling(false);
    }
  };

  const handleResume = async () => {
    setResuming(true);
    try {
      await billingService.resumeSubscription();
      showToast({
        title: 'Subscription resumed',
        description: 'Pending cancellation or scheduled downgrade has been cleared.',
        variant: 'success',
      });
      await loadBilling();
    } catch (err) {
      showToast({
        title: 'Unable to resume',
        description: err?.message || 'Could not resume subscription.',
        variant: 'error',
      });
    } finally {
      setResuming(false);
    }
  };

  const handleDownloadInvoice = async (invoice) => {
    try {
      const { text, filename } = await billingService.downloadInvoiceReceipt(invoice.id);
      triggerTextDownload(text, filename);
      showToast({
        title: 'Invoice downloaded',
        description: `Saved receipt ${invoice.invoice_number}.`,
        variant: 'success',
      });
    } catch (err) {
      showToast({
        title: 'Download failed',
        description: err?.message || 'Unable to download invoice receipt.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Breadcrumbs items={[{ label: 'Account' }, { label: 'Billing & Subscription' }]} />
          <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-2xl">
            Billing & Subscription
          </h1>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Manage your active plan, review real-time quota limits, and download verified billing receipts.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={loadBilling}
            disabled={loading}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Refresh
          </Button>
          <Button to="/app/plans" variant="primary" size="sm">
            Compare All Plans
          </Button>
        </div>
      </div>

      {loading && !current ? (
        <div className="space-y-4">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : error && !current ? (
        <ErrorState title="Could not load billing data" description={error} onRetry={loadBilling} />
      ) : (
        <>
          {/* Payment Provider Truthful Status Banner */}
          {provider && !provider.configured && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs leading-relaxed text-[var(--color-text-primary)]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" strokeWidth={1.75} aria-hidden="true" />
              <div>
                <p className="font-semibold">Payment provider pending configuration</p>
                <p className="mt-0.5 text-[var(--color-text-secondary)]">
                  {provider.message} Free plan features remain active; paid plan upgrades require
                  server-side payment provider credentials and verified webhook confirmation.
                </p>
              </div>
            </div>
          )}

          {/* Current Subscription & Entitlements */}
          <div className="grid gap-5 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <CardTitle as="h2">
                    Current Plan: {entitlements?.effective_plan_name || subscription?.plan?.name || 'Free'}
                  </CardTitle>
                  <CardDescription>
                    {subscription?.plan?.description ||
                      'Default Free tier with verified backend quota enforcement.'}
                  </CardDescription>
                </div>
                <Badge variant={statusBadgeVariant(entitlements?.subscription_status || subscription?.status)}>
                  {entitlements?.subscription_status || subscription?.status || 'free_default'}
                </Badge>
              </CardHeader>
              <CardContent className="space-y-4">
                <dl className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
                    <dt className="text-xs text-[var(--color-text-muted)]">Billing Price</dt>
                    <dd className="mt-1 text-base font-semibold tabular-nums text-[var(--color-text-primary)]">
                      {subscription?.plan
                        ? `${formatMoney(subscription.plan.price_amount, subscription.plan.currency)} / ${subscription.plan.billing_interval}`
                        : '$0.00 / monthly'}
                    </dd>
                  </div>
                  <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
                    <dt className="text-xs text-[var(--color-text-muted)]">Current Period End</dt>
                    <dd className="mt-1 text-base font-semibold text-[var(--color-text-primary)]">
                      {formatDate(subscription?.current_period_end)}
                    </dd>
                  </div>
                  <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
                    <dt className="text-xs text-[var(--color-text-muted)]">Grace / Trial End</dt>
                    <dd className="mt-1 text-base font-semibold text-[var(--color-text-primary)]">
                      {formatDate(subscription?.grace_period_end || subscription?.trial_end)}
                    </dd>
                  </div>
                </dl>

                {subscription?.cancel_at_period_end && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-sm)] border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
                    <span>
                      Scheduled for cancellation on {formatDate(subscription.current_period_end)}.
                    </span>
                    <Button size="sm" variant="outline" loading={resuming} onClick={handleResume}>
                      Resume Subscription
                    </Button>
                  </div>
                )}

                {subscription?.pending_plan && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs">
                    <span>
                      Scheduled downgrade to <strong>{subscription.pending_plan.name}</strong> at period end.
                    </span>
                    <Button size="sm" variant="outline" loading={resuming} onClick={handleResume}>
                      Keep Current Plan
                    </Button>
                  </div>
                )}

                {entitlements?.features && (
                  <div>
                    <p className="mb-2 text-xs font-medium text-[var(--color-text-muted)]">
                      Included Feature Entitlements
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(entitlements.features).map(([key, enabled]) => (
                        <span
                          key={key}
                          className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-1 text-[11px] text-[var(--color-text-secondary)]"
                        >
                          <Check
                            className={`h-3 w-3 ${enabled ? 'text-emerald-600' : 'text-[var(--color-text-muted)] opacity-40'}`}
                            strokeWidth={2}
                            aria-hidden="true"
                          />
                          {key.replaceAll('_', ' ')}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
              <CardFooter className="flex-wrap justify-between gap-2">
                <Link
                  to="/app/analytics/usage"
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
                >
                  <span>View full usage analytics</span>
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </Link>
                {subscription &&
                  subscription.plan &&
                  !subscription.plan.is_default_free &&
                  !subscription.cancel_at_period_end &&
                  subscription.status !== 'cancelled' && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setCancelOpen(true)}
                    >
                      Cancel Subscription
                    </Button>
                  )}
              </CardFooter>
            </Card>

            {/* Current Usage Quotas */}
            <Card>
              <CardHeader>
                <CardTitle as="h2">Live Plan Usage</CardTitle>
                <CardDescription>Updated from backend usage counters.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3.5">
                <QuotaProgressBar
                  label="AI requests (today)"
                  used={usage?.ai_daily_requests ?? 0}
                  limit={entitlements?.limits?.ai_daily_requests ?? 0}
                />
                <QuotaProgressBar
                  label="AI requests (month)"
                  used={usage?.ai_monthly_requests ?? 0}
                  limit={entitlements?.limits?.ai_monthly_requests ?? 0}
                />
                <QuotaProgressBar
                  label="Scheduled emails queued"
                  used={usage?.pending_scheduled_emails ?? 0}
                  limit={entitlements?.limits?.scheduled_emails_pending_max ?? 0}
                />
                <QuotaProgressBar
                  label="Active automations"
                  used={usage?.active_automation_rules ?? 0}
                  limit={entitlements?.limits?.active_automation_rules_max ?? 0}
                />
              </CardContent>
            </Card>
          </div>

          {/* Quick Plan Switcher */}
          {plans.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle as="h2">Available Plans</CardTitle>
                <CardDescription>
                  Switch plans or initiate verified checkout. Downgrades preserve all historical emails, drafts, and rules.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-5">
                  {plans.map((plan) => {
                    const isCurrent = entitlements?.effective_plan_code === plan.code;
                    return (
                      <div
                        key={plan.id || plan.code}
                        className="flex flex-col justify-between rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4"
                      >
                        <div className="space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                              {plan.name}
                            </h3>
                            {isCurrent && <Badge variant="primary">Current</Badge>}
                          </div>
                          <p className="text-lg font-semibold tabular-nums text-[var(--color-text-primary)]">
                            {formatMoney(plan.price_amount, plan.currency)}
                            <span className="text-xs font-normal text-[var(--color-text-muted)]">
                              /{plan.billing_interval}
                            </span>
                          </p>
                          <p className="text-xs text-[var(--color-text-secondary)]">
                            {plan.description}
                          </p>
                          <ul className="space-y-1 pt-1 text-[11px] text-[var(--color-text-secondary)]">
                            <li>• {Number(plan.limits?.ai_monthly_requests || 0).toLocaleString()} AI reqs/mo</li>
                            <li>• {Number(plan.limits?.scheduled_emails_pending_max || 0).toLocaleString()} queued schedules</li>
                            <li>• {Number(plan.limits?.active_automation_rules_max || 0).toLocaleString()} active rules</li>
                          </ul>
                        </div>

                        <div className="mt-4">
                          <Button
                            type="button"
                            size="sm"
                            variant={isCurrent ? 'outline' : 'primary'}
                            className="w-full"
                            disabled={isCurrent || Boolean(busyPlan)}
                            loading={busyPlan === plan.code}
                            onClick={() => handlePlanSelect(plan)}
                          >
                            {isCurrent
                              ? 'Active Plan'
                              : plan.is_default_free
                                ? 'Switch to Free'
                                : 'Select Plan'}
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          )}

          {/* Verified Invoices */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-[var(--color-primary)]" strokeWidth={1.75} aria-hidden="true" />
                <CardTitle as="h2">Verified Invoices & Receipts</CardTitle>
              </div>
              <CardDescription>
                Invoices are issued strictly after verified payment provider webhook confirmation.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {invoices.length === 0 ? (
                <EmptyState
                  compact
                  icon={FileText}
                  title="No verified invoices yet"
                  description="Invoices appear here only after a verified paid billing transaction settles."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-3 font-medium">Invoice #</th>
                        <th className="py-2 pr-3 font-medium">Plan</th>
                        <th className="py-2 pr-3 font-medium">Issued</th>
                        <th className="py-2 pr-3 font-medium">Status</th>
                        <th className="py-2 pr-3 font-medium">Total</th>
                        <th className="py-2 text-right font-medium">Receipt</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--color-border)]">
                      {invoices.map((inv) => (
                        <tr key={inv.id}>
                          <td className="font-code py-2.5 pr-3 font-medium text-[var(--color-text-primary)]">
                            {inv.invoice_number}
                          </td>
                          <td className="py-2.5 pr-3 text-[var(--color-text-secondary)]">
                            {inv.plan_name_snapshot}
                          </td>
                          <td className="py-2.5 pr-3 text-[var(--color-text-secondary)]">
                            {formatDate(inv.issued_at)}
                          </td>
                          <td className="py-2.5 pr-3">
                            <Badge variant={statusBadgeVariant(inv.status)}>{inv.status}</Badge>
                          </td>
                          <td className="py-2.5 pr-3 font-medium tabular-nums text-[var(--color-text-primary)]">
                            {formatMoney(inv.total_amount, inv.currency)}
                          </td>
                          <td className="py-2.5 text-right">
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() => handleDownloadInvoice(inv)}
                              leftIcon={<Download className="h-3.5 w-3.5" strokeWidth={1.75} />}
                            >
                              Download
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

          {/* Payment Transactions & Subscription History */}
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <CreditCard className="h-4 w-4 text-[var(--color-primary)]" strokeWidth={1.75} aria-hidden="true" />
                  <CardTitle as="h2">Payment Transactions</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                {transactions.length === 0 ? (
                  <EmptyState
                    compact
                    icon={CreditCard}
                    title="No payment transactions"
                    description="Completed and failed payment provider attempts appear here."
                  />
                ) : (
                  <ul className="divide-y divide-[var(--color-border)] text-xs">
                    {transactions.map((tx) => (
                      <li key={tx.id} className="flex items-center justify-between gap-2 py-2.5">
                        <div>
                          <p className="font-medium text-[var(--color-text-primary)]">
                            {tx.plan_name || tx.plan_code} · {formatMoney(tx.amount, tx.currency)}
                          </p>
                          <p className="text-[11px] text-[var(--color-text-muted)]">
                            {formatDate(tx.created_at)} · {tx.provider}
                            {tx.signature_verified ? ' · verified webhook' : ''}
                          </p>
                        </div>
                        <Badge variant={statusBadgeVariant(tx.status)}>{tx.status}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-[var(--color-primary)]" strokeWidth={1.75} aria-hidden="true" />
                  <CardTitle as="h2">Subscription History</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                {events.length === 0 ? (
                  <EmptyState
                    compact
                    icon={History}
                    title="No subscription events yet"
                    description="Plan upgrades, downgrades, renewals, and cancellations are logged here."
                  />
                ) : (
                  <ul className="divide-y divide-[var(--color-border)] text-xs">
                    {events.map((ev) => (
                      <li key={ev.id} className="py-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-[var(--color-text-primary)]">
                            {ev.event_type.replaceAll('_', ' ')}
                          </span>
                          <span className="text-[11px] text-[var(--color-text-muted)]">
                            {formatDate(ev.created_at)}
                          </span>
                        </div>
                        {ev.reason && (
                          <p className="mt-0.5 text-[11px] text-[var(--color-text-secondary)]">
                            {ev.reason}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)]" strokeWidth={1.75} aria-hidden="true" />
            <p>
              MailGenius AI never stores card numbers or raw payment secrets. Checkout and billing
              verification are handled via server-side payment provider integration with cryptographic
              webhook signature checks.
            </p>
          </div>
        </>
      )}

      {/* Explicit Cancellation Confirmation Dialog */}
      <Dialog
        open={cancelOpen}
        onClose={closeCancelDialog}
        onConfirm={handleConfirmCancel}
        title="Cancel subscription?"
        description="Confirm whether to keep access until the end of your current billing cycle or downgrade to the Free plan immediately. Your existing data will not be deleted."
        confirmLabel="Confirm Cancellation"
        cancelLabel="Keep Subscription"
        intent="destructive"
        loading={cancelling}
      >
        <div className="space-y-3">
          <label className="flex items-center gap-2 text-xs text-[var(--color-text-primary)]">
            <input
              type="checkbox"
              checked={cancelAtPeriodEnd}
              onChange={(e) => setCancelAtPeriodEnd(e.target.checked)}
            />
            Cancel at the end of my current billing period (recommended)
          </label>
          <Input
            label="Reason (optional)"
            placeholder="Tell us why you are cancelling..."
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
          />
          <div className="flex items-start gap-2 rounded-[var(--radius-sm)] bg-[var(--color-surface-subtle)] p-2.5 text-[11px] text-[var(--color-text-secondary)]">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Downgrading to Free preserves all saved drafts, emails, and history.</span>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
