import { useCallback, useEffect, useState } from 'react';
import { Shield, SlidersHorizontal } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useAIStatus } from '@/hooks/useAIStatus';
import { useAIUsage } from '@/hooks/useAIUsage';
import aiService from '@/services/aiService';
import PageHeader from '@/components/layout/PageHeader';
import AIConnectionStatus from '@/components/ai/AIConnectionStatus';
import AIUsageSummary from '@/components/ai/AIUsageSummary';
import AIErrorMessage from '@/components/ai/AIErrorMessage';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui';

/**
 * Phase 09 AI Engine Status & Usage Diagnostics Page (/app/ai/status).
 * Renders inside the existing Phase 07 AppShell without duplicating layout chrome.
 */
export default function AIEngineStatusPage() {
  const { user } = useAuth();
  const isAdmin = Boolean(user?.is_staff || user?.role === 'admin');

  const {
    summary,
    requests,
    pagination,
    setPage,
    loading: usageLoading,
    error: usageError,
    refresh: refreshUsage,
  } = useAIUsage();

  const handleAfterTest = useCallback(async () => {
    await refreshUsage();
  }, [refreshUsage]);

  const {
    status,
    loading: statusLoading,
    error: statusError,
    refresh: refreshStatus,
    testing,
    testResult,
    testError,
    runConnectionTest,
  } = useAIStatus({ onTestComplete: handleAfterTest });

  const [adminConfig, setAdminConfig] = useState(null);
  const [adminError, setAdminError] = useState(null);

  useEffect(() => {
    if (!isAdmin) {
      setAdminConfig(null);
      setAdminError(null);
      return undefined;
    }
    const controller = new AbortController();
    aiService
      .getAdminConfig({ signal: controller.signal })
      .then((response) => {
        setAdminConfig(response?.data ?? null);
        setAdminError(null);
      })
      .catch((err) => {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setAdminError(err);
      });
    return () => controller.abort();
  }, [isAdmin]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Engine Status"
        description="Verify server-side Google Gemini connectivity, active model configuration, and your personal AI request usage."
        breadcrumbs={[{ label: 'AI Tools' }, { label: 'AI Engine Status' }]}
        meta={<Badge variant="brand">Phase 09</Badge>}
        actions={
          <Button
            to="/app/settings/writing"
            variant="outline"
            size="sm"
            leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            AI Writing Defaults
          </Button>
        }
      />

      <AIConnectionStatus
        status={status}
        loading={statusLoading}
        error={statusError}
        testing={testing}
        testResult={testResult}
        testError={testError}
        onRefresh={refreshStatus}
        onTestConnection={runConnectionTest}
      />

      <AIUsageSummary
        summary={summary}
        requests={requests}
        pagination={pagination}
        loading={usageLoading}
        error={usageError}
        onRefresh={refreshUsage}
        onPageChange={setPage}
      />

      {isAdmin && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center gap-2">
              <Shield
                className="h-4 w-4 text-[var(--color-primary)]"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <CardTitle as="h2">Admin AI Engine Configuration</CardTitle>
              <Badge variant="neutral">Admin Only</Badge>
            </div>
            <CardDescription>
              Non-secret server diagnostics from <span className="font-code">/api/v1/ai/admin/config/</span>.
              Secret credentials are never exposed.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {adminError && (
              <AIErrorMessage
                title="Unable to load admin AI configuration"
                error={adminError}
              />
            )}

            {adminConfig && (
              <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">API Key Status</dt>
                  <dd className="mt-1 font-medium text-[var(--color-text-primary)]">
                    {adminConfig.api_key_configured ? 'Configured on server' : 'Not configured'}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Configured Model</dt>
                  <dd className="mt-1 font-code text-xs font-semibold text-[var(--color-text-primary)]">
                    {adminConfig.model}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Retry Backoff</dt>
                  <dd className="mt-1 font-code text-xs text-[var(--color-text-primary)] tabular-nums">
                    {adminConfig.retry_backoff_seconds}s base · max {adminConfig.max_retries}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--color-text-muted)]">Registered Prompts</dt>
                  <dd className="mt-1 font-code text-xs text-[var(--color-text-primary)] tabular-nums">
                    {(adminConfig.registered_prompts || []).length} infrastructure template(s)
                  </dd>
                </div>
              </dl>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
