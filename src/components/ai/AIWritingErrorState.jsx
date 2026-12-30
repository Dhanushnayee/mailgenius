import AIErrorMessage from '@/components/ai/AIErrorMessage';

/**
 * Error feedback component for Phase 11 writing tools.
 * Preserves user input and offers safe retry when appropriate.
 */
export default function AIWritingErrorState({
  error,
  onRetry = null,
  className = '',
}) {
  if (!error) return null;

  const isAuthExpired = error?.status === 401 || error?.code === 'authentication_expired';
  const isQuotaOrRateLimit =
    error?.status === 429 ||
    error?.code === 'ai_usage_limit_exceeded' ||
    error?.code === 'ai_rate_limited';

  const title = isAuthExpired
    ? 'Session expired'
    : isQuotaOrRateLimit
      ? 'Usage or rate limit reached'
      : 'Could not improve email';

  return (
    <AIErrorMessage
      error={error}
      title={title}
      onRetry={!isAuthExpired ? onRetry : null}
      retryLabel="Try again"
      className={className}
    />
  );
}
