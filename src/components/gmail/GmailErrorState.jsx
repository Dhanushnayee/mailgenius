import { ErrorState } from '@/components/ui';

/**
 * Accessible error state for Gmail inbox, message, thread, draft, and synchronization failures.
 */
export default function GmailErrorState({
  variant = 'panel',
  title = 'Unable to load Gmail data',
  error = null,
  description = '',
  onRetry = null,
  retryLabel = 'Try again',
  action = null,
  className = '',
}) {
  const safeMessage =
    description ||
    error?.message ||
    'We could not complete your Gmail request right now. Please try again.';

  return (
    <ErrorState
      variant={variant}
      title={title}
      description={safeMessage}
      requestId={error?.requestId || ''}
      onRetry={onRetry}
      retryLabel={retryLabel}
      action={action}
      className={className}
    />
  );
}
