/**
 * Phase 14 Google OAuth 2.0 UI constants, status metadata, and safe error messages.
 * Never contains client secrets, tokens, or private OAuth credentials.
 */

export const GOOGLE_CONNECTION_STATUS_META = {
  connected: {
    label: 'Connected',
    variant: 'success',
    description: 'Your verified Google account is actively linked.',
  },
  disconnected: {
    label: 'Not Connected',
    variant: 'neutral',
    description: 'No Google account is currently linked.',
  },
  expired: {
    label: 'Expired',
    variant: 'warning',
    description: 'Your Google authorization has expired and needs to be reconnected.',
  },
  revoked: {
    label: 'Revoked',
    variant: 'error',
    description: 'Access was revoked in Google Account security settings. Reconnect to restore.',
  },
  reauthorization_required: {
    label: 'Reauthorization Required',
    variant: 'warning',
    description: 'Please reconnect your Google account to re-verify access.',
  },
  error: {
    label: 'Verification Error',
    variant: 'error',
    description: 'The last connection check failed. Try verifying or reconnecting.',
  },
};

export const GOOGLE_OAUTH_ERROR_MESSAGES = {
  google_oauth_not_configured:
    'Google OAuth is not configured on this server yet. Contact your administrator to set up Google Cloud credentials.',
  google_encryption_not_configured:
    'Server token encryption is not configured yet. Contact your administrator before connecting Google.',
  access_denied: 'Authorization was cancelled. No Google account was connected.',
  invalid_oauth_state:
    'Your authorization session is invalid or expired. Please click Connect Google Account to try again.',
  oauth_state_expired:
    'Your authorization session expired before completing. Please start the connection again.',
  oauth_state_replayed:
    'This authorization link was already used. Your current connection status is shown below.',
  oauth_state_user_mismatch:
    'The authorization session did not match your signed-in MailGenius AI account. Please try again.',
  session_required:
    'Your MailGenius AI session expired during sign-in. Sign in again and retry connecting Google.',
  missing_authorization_code:
    'Google did not return an authorization code. Please try connecting again.',
  authorization_code_expired:
    'The Google authorization code expired before completion. Please try connecting again.',
  token_exchange_failed:
    'Unable to complete Google authorization. Please try again in a moment.',
  identity_verification_failed:
    'Google account verification failed. Ensure your Google email address is verified and try again.',
  google_account_already_linked:
    'This Google account cannot be linked to your MailGenius AI account.',
  reauthorization_required:
    'Your Google connection expired or was revoked. Please reconnect your Google account.',
  google_provider_error:
    'Google returned an authorization error. Please try connecting again.',
  gmail_scope_not_granted:
    'Gmail read-only permission was not granted. Your existing Google account link remains unchanged.',
  gmail_send_scope_not_granted:
    'Gmail sending permission was not granted. Your draft and existing Google account link remain unchanged.',
  default: 'Unable to connect your Google account. Please try again.',
};

export const PHASE_14_DEFAULT_SCOPE_DETAILS = [
  {
    scope: 'openid',
    label: 'Google Account Identity',
    description: 'Verifies your unique Google account identifier to link your account securely.',
    category: 'identity',
  },
  {
    scope: 'email',
    label: 'Verified Email Address',
    description: 'Displays your verified Google email address on your Connected Accounts page.',
    category: 'identity',
  },
  {
    scope: 'profile',
    label: 'Basic Profile Information',
    description: 'Displays your Google display name and profile picture in MailGenius AI.',
    category: 'identity',
  },
];

export function resolveGoogleOAuthErrorMessage(errorCode, fallbackMessage = '') {
  if (errorCode && GOOGLE_OAUTH_ERROR_MESSAGES[errorCode]) {
    return GOOGLE_OAUTH_ERROR_MESSAGES[errorCode];
  }
  if (fallbackMessage && typeof fallbackMessage === 'string') {
    return fallbackMessage;
  }
  return GOOGLE_OAUTH_ERROR_MESSAGES.default;
}

export function isTrustedGoogleAuthorizationUrl(url) {
  if (!url || typeof url !== 'string') {
    return false;
  }
  try {
    const parsed = new URL(url);
    return (
      parsed.protocol === 'https:' &&
      parsed.hostname === 'accounts.google.com' &&
      parsed.pathname.startsWith('/o/oauth2/')
    );
  } catch {
    return false;
  }
}

export function formatConnectionTimestamp(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}
