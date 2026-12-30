import { CheckCircle2, Clock, Cpu, RefreshCw, ShieldCheck, Zap } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Skeleton,
} from '@/components/ui';
import AIErrorMessage from '@/components/ai/AIErrorMessage';
import AIStatusIndicator from '@/components/ai/AIStatusIndicator';

function formatTimestamp(isoString) {
  if (!isoString) return 'Never tested';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return parsed.toLocaleString();
}

function formatTokenCount(value) {
  if (value === null || value === undefined) return 'Unavailable';
  return Number(value).toLocaleString();
}

/**
 * Displays real server-side Gemini readiness, active model configuration,
 * and an explicit "Test Gemini Connection" action backed by POST /api/v1/ai/test-connection/.
 * Never exposes or collects API keys in the browser.
 */
export default function AIConnectionStatus({
  status,
  loading = false,
  error = null,
  testing = false,
  testResult = null,
  testError = null,
  onRefresh,
  onTestConnection,
}) {
  const lastCheck = status?.last_connection_test ?? null;

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <CardTitle as="h2">Gemini API Engine Status</CardTitle>
            {!loading && status && <AIStatusIndicator status={status.status} />}
          </div>
          <CardDescription>
            Server-side Google Gemini integration managed securely via backend environment
            variables. API keys are never transmitted to the browser.
          </CardDescription>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRefresh}
            disabled={loading || testing}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Refresh
          </Button>
          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={onTestConnection}
            loading={testing}
            disabled={loading || testing}
            leftIcon={<Zap className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            {testing ? 'Testing Connection...' : 'Test Gemini Connection'}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        {loading && !status && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </div>
        )}

        {error && (
          <AIErrorMessage
            title="Unable to load AI engine status"
            error={error}
            onRetry={onRefresh}
          />
        )}

        {status && (
          <>
            {status.configuration_issue && (
              <div
                role="status"
                className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3.5 text-sm text-[var(--color-warning-text)]"
              >
                <p className="font-medium">Server configuration required</p>
                <p className="mt-1 leading-relaxed">{status.configuration_issue}</p>
              </div>
            )}

            <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
                <dt className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                  <Cpu className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  <span>Active Provider &amp; Model</span>
                </dt>
                <dd className="mt-1.5 font-code text-sm font-semibold text-[var(--color-text-primary)]">
                  {status.model || 'Not set'}
                </dd>
                <p className="mt-0.5 text-xs capitalize text-[var(--color-text-muted)]">
                  Provider: {status.provider || 'gemini'}
                </p>
              </div>

              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
                <dt className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                  <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  <span>Server SDK &amp; Security</span>
                </dt>
                <dd className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">
                  {status.sdk_available ? 'google-genai installed' : 'SDK not installed'}
                </dd>
                <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                  Server-side only · Key hidden
                </p>
              </div>

              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
                <dt className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                  <Clock className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  <span>Timeout &amp; Retry Policy</span>
                </dt>
                <dd className="mt-1.5 font-code text-sm font-semibold text-[var(--color-text-primary)] tabular-nums">
                  {status.timeout_seconds}s · {status.max_retries} retries
                </dd>
                <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                  Max output: {Number(status.max_output_tokens || 0).toLocaleString()} tokens
                </p>
              </div>

              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
                <dt className="text-xs text-[var(--color-text-muted)]">Last Connection Check</dt>
                <dd className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">
                  {lastCheck ? (
                    <span className="inline-flex items-center gap-1.5">
                      <Badge variant={lastCheck.connected ? 'success' : 'error'}>
                        {lastCheck.connected ? 'Connected' : lastCheck.status}
                      </Badge>
                      {lastCheck.duration_ms ? (
                        <span className="font-code text-xs text-[var(--color-text-muted)] tabular-nums">
                          {lastCheck.duration_ms}ms
                        </span>
                      ) : null}
                    </span>
                  ) : (
                    'Not tested yet'
                  )}
                </dd>
                <p className="mt-1 text-xs text-[var(--color-text-muted)]">
                  {lastCheck ? formatTimestamp(lastCheck.checked_at) : 'Run a live test above'}
                </p>
              </div>
            </dl>
          </>
        )}

        {testError && (
          <AIErrorMessage
            title="Gemini connectivity test failed"
            error={testError}
            onRetry={onTestConnection}
            retryLabel="Retry Connection Test"
          />
        )}

        {testResult && (
          <div
            role="status"
            className="rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] p-4 text-sm text-[var(--color-success-text)]"
          >
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-semibold">Gemini API connection verified</p>
                <p className="leading-relaxed">
                  Model <span className="font-code font-medium">{testResult.model}</span> responded
                  in <span className="font-code tabular-nums">{testResult.duration_ms}ms</span> (
                  {testResult.attempt_count}{' '}
                  {testResult.attempt_count === 1 ? 'attempt' : 'attempts'}).
                </p>
                <p className="font-code text-xs opacity-90">
                  Tokens — Input: {formatTokenCount(testResult.usage?.input_tokens)} · Output:{' '}
                  {formatTokenCount(testResult.usage?.output_tokens)} · Total:{' '}
                  {formatTokenCount(testResult.usage?.total_tokens)}
                </p>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
