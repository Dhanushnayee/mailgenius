import { Button, Spinner } from '@/components/ui';
import GoogleLogo from './GoogleLogo';

/**
 * Primary action button for initiating Google OAuth 2.0 connection,
 * reauthorization, or switching linked Google accounts.
 */
export default function GoogleConnectButton({
  onClick,
  loading = false,
  disabled = false,
  label = 'Connect Google Account',
  variant = 'primary',
  size = 'md',
  className = '',
}) {
  return (
    <Button
      type="button"
      variant={variant}
      size={size}
      disabled={disabled || loading}
      onClick={onClick}
      className={`gap-2 ${className}`.trim()}
    >
      {loading ? (
        <>
          <Spinner size="sm" aria-hidden="true" />
          <span>Redirecting to Google...</span>
        </>
      ) : (
        <>
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-white p-0.5">
            <GoogleLogo className="h-4 w-4" />
          </span>
          <span>{label}</span>
        </>
      )}
    </Button>
  );
}
