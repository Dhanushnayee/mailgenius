import { useCallback, useEffect, useState } from 'react';
import { Check, Info, Sparkles } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import { billingService } from '@/services/billingService';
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
  ErrorState,
  Skeleton,
} from '@/components/ui';

function formatPrice(amount, currency = 'USD') {
  const num = Number(amount ?? 0);
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: currency || 'USD',
  }).format(Number.isNaN(num) ? 0 : num);
}

/**
 * Phase 19 Subscription Plans Comparison Page (/app/plans).
 */
export default function PlansPage() {
  useDocumentTitle('Subscription Plans');
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [plans, setPlans] = useState([]);
  const [pricingNotice, setPricingNotice] = useState('');
  const [currentCode, setCurrentCode] = useState('free');
  const [providerStatus, setProviderStatus] = useState(null);
  const [busyPlan, setBusyPlan] = useState('');

  const loadPlans = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [plansRes, currRes] = await Promise.all([
        billingService.getPlans(),
        billingService.getCurrentSubscription().catch(() => null),
      ]);
      setPlans(plansRes?.data?.plans || []);
      setPricingNotice(plansRes?.data?.pricing_notice || '');
      if (currRes?.data?.entitlements?.effective_plan_code) {
        setCurrentCode(currRes.data.entitlements.effective_plan_code);
      }
      if (currRes?.data?.payment_provider) {
        setProviderStatus(currRes.data.payment_provider);
      }
    } catch (err) {
      setError(err?.message || 'Unable to load subscription plans.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPlans();
  }, [loadPlans]);

  const handleSelect = async (plan) => {
    setBusyPlan(plan.code);
    try {
      const res = await billingService.initiateCheckout({ planCode: plan.code });
      const checkoutUrl = res?.data?.checkout_url;
      if (checkoutUrl) {
        window.location.assign(checkoutUrl);
        return;
      }
      showToast({
        title: `${plan.name} activated`,
        description: res?.message || 'Your subscription plan was updated.',
        variant: 'success',
      });
      await loadPlans();
    } catch (err) {
      showToast({
        title: 'Checkout unavailable',
        description:
          err?.message ||
          'Paid checkout is unavailable until payment provider credentials are configured.',
        variant: 'error',
      });
    } finally {
      setBusyPlan('');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Breadcrumbs
            items={[
              { label: 'Billing', to: '/app/billing' },
              { label: 'Plans' },
            ]}
          />
          <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-2xl">
            Subscription Plans
          </h1>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Compare configurable workspace quotas and feature entitlements across tiers.
          </p>
        </div>
        <Button to="/app/billing" variant="outline" size="sm">
          Back to Billing Overview
        </Button>
      </div>

      {pricingNotice && (
        <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)]" strokeWidth={1.75} aria-hidden="true" />
          <p>{pricingNotice}</p>
        </div>
      )}

      {providerStatus && !providerStatus.configured && (
        <div className="rounded-[var(--radius-md)] border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-[var(--color-text-primary)]">
          <strong>Payment provider status:</strong> {providerStatus.message}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
        </div>
      ) : error ? (
        <ErrorState title="Could not load plans" description={error} onRetry={loadPlans} />
      ) : (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {plans.map((plan) => {
            const isCurrent = currentCode === plan.code;
            const featureEntries = Object.entries(plan.features || {});
            return (
              <Card key={plan.id || plan.code} className="flex flex-col justify-between">
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle as="h2">{plan.name}</CardTitle>
                    <div className="flex items-center gap-1.5">
                      {plan.is_initial_seed_config && (
                        <Badge variant="neutral">Configurable template</Badge>
                      )}
                      {isCurrent && <Badge variant="primary">Current Plan</Badge>}
                    </div>
                  </div>
                  <CardDescription>{plan.description}</CardDescription>
                  <div className="pt-2">
                    <span className="text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                      {formatPrice(plan.price_amount, plan.currency)}
                    </span>
                    <span className="text-xs text-[var(--color-text-muted)]">
                      {' '}
                      / {plan.billing_interval}
                    </span>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs">
                    <p className="mb-1.5 font-medium text-[var(--color-text-primary)]">Usage Limits</p>
                    <ul className="space-y-1 text-[var(--color-text-secondary)]">
                      <li>Daily AI requests: {Number(plan.limits?.ai_daily_requests || 0).toLocaleString()}</li>
                      <li>Monthly AI requests: {Number(plan.limits?.ai_monthly_requests || 0).toLocaleString()}</li>
                      <li>Monthly AI tokens: {Number(plan.limits?.ai_monthly_tokens || 0).toLocaleString()}</li>
                      <li>Queued scheduled emails: {Number(plan.limits?.scheduled_emails_pending_max || 0).toLocaleString()}</li>
                      <li>Active automation rules: {Number(plan.limits?.active_automation_rules_max || 0).toLocaleString()}</li>
                      <li>Gmail connections: {Number(plan.limits?.gmail_accounts_max || 0).toLocaleString()}</li>
                    </ul>
                  </div>

                  <ul className="space-y-1.5 text-xs">
                    {featureEntries.map(([featKey, enabled]) => (
                      <li
                        key={featKey}
                        className={enabled ? 'flex items-center gap-2 text-[var(--color-text-primary)]' : 'flex items-center gap-2 text-[var(--color-text-muted)] line-through'}
                      >
                        <Check className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
                        <span className="capitalize">{featKey.replaceAll('_', ' ')}</span>
                      </li>
                    ))}
                  </ul>
                </CardContent>

                <CardFooter>
                  <Button
                    type="button"
                    size="sm"
                    variant={isCurrent ? 'outline' : 'primary'}
                    className="w-full"
                    disabled={isCurrent || Boolean(busyPlan)}
                    loading={busyPlan === plan.code}
                    leftIcon={!isCurrent ? <Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
                    onClick={() => handleSelect(plan)}
                  >
                    {isCurrent
                      ? 'Current Active Plan'
                      : plan.is_default_free
                        ? 'Activate Free Plan'
                        : `Upgrade to ${plan.name}`}
                  </Button>
                </CardFooter>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
