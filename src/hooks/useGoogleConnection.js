import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { resolveGoogleOAuthErrorMessage } from '@/constants/googleIntegration';
import { googleIntegrationService } from '@/services/googleIntegrationService';
import { useToast } from '@/hooks/useToast';

function defaultRedirectToGoogle(authorizationUrl) {
  window.location.assign(authorizationUrl);
}

/**
 * Stateful hook managing Google OAuth 2.0 connection lifecycle, callback feedback,
 * verification, reauthorization, account switching, and safe disconnection.
 */
export function useGoogleConnection({
  returnTarget = 'settings',
  onRedirect = defaultRedirectToGoogle,
} = {}) {
  const location = useLocation();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [statusData, setStatusData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState(null);
  const [isConnecting, setIsConnecting] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [isDisconnecting, setIsDisconnecting] = useState(false);

  const handledCallbackKeyRef = useRef('');

  const fetchStatus = useCallback(async ({ signal, silent = false } = {}) => {
    if (!silent) {
      setIsLoading(true);
    }
    setLoadError('');
    try {
      const data = await googleIntegrationService.getStatus({ signal });
      setStatusData(data);
      return data;
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') {
        return null;
      }
      const message = err?.message || 'Unable to load Google connection status.';
      setLoadError(message);
      return null;
    } finally {
      if (!silent) {
        setIsLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchStatus({ signal: controller.signal });
    return () => controller.abort();
  }, [fetchStatus]);

  // Process backend callback query parameters ONCE, refresh real status, and clean URL
  // so browser refreshes never replay notifications or duplicate requests.
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const oauthStatus = params.get('oauth_status');
    const oauthError = params.get('oauth_error');
    if (!oauthStatus) {
      return;
    }

    const callbackKey = `${location.pathname}?${location.search}`;
    if (handledCallbackKeyRef.current === callbackKey) {
      return;
    }
    handledCallbackKeyRef.current = callbackKey;

    const cleanParams = new URLSearchParams(location.search);
    cleanParams.delete('oauth_status');
    cleanParams.delete('oauth_error');
    const nextSearch = cleanParams.toString();
    navigate(`${location.pathname}${nextSearch ? `?${nextSearch}` : ''}`, { replace: true });

    if (oauthStatus === 'connected' || oauthStatus === 'reauthorized') {
      setActionError(null);
      fetchStatus({ silent: true }).then((fresh) => {
        if (fresh?.connected) {
          showToast({
            title:
              oauthStatus === 'reauthorized'
                ? 'Google account reauthorized'
                : 'Google account connected',
            description: fresh.google_email
              ? `Verified and linked ${fresh.google_email}.`
              : 'Your Google account has been verified and linked.',
            variant: 'success',
          });
        }
      });
    } else if (oauthStatus === 'cancelled') {
      const msg = resolveGoogleOAuthErrorMessage('access_denied');
      setActionError({ code: 'access_denied', message: msg });
      showToast({
        title: 'Google authorization cancelled',
        description: msg,
        variant: 'info',
      });
      fetchStatus({ silent: true });
    } else {
      const msg = resolveGoogleOAuthErrorMessage(oauthError);
      setActionError({ code: oauthError || 'oauth_error', message: msg });
      showToast({
        title: 'Google connection failed',
        description: msg,
        variant: 'error',
      });
      fetchStatus({ silent: true });
    }
  }, [fetchStatus, location.pathname, location.search, navigate, showToast]);

  const startOAuthFlow = useCallback(
    async (mode = 'connect') => {
      if (isConnecting) return false;
      setIsConnecting(true);
      setActionError(null);
      try {
        const result = await googleIntegrationService.initiateConnect({
          mode,
          returnTarget,
        });
        onRedirect(result.authorization_url);
        return true;
      } catch (err) {
        const message = resolveGoogleOAuthErrorMessage(err?.code, err?.message);
        setActionError({ code: err?.code || 'connect_failed', message });
        showToast({
          title: 'Could not start Google connection',
          description: message,
          variant: 'error',
        });
        setIsConnecting(false);
        return false;
      }
    },
    [isConnecting, onRedirect, returnTarget, showToast],
  );

  const verifyConnection = useCallback(async () => {
    if (isVerifying) return null;
    setIsVerifying(true);
    setActionError(null);
    try {
      const updated = await googleIntegrationService.verifyConnection();
      setStatusData(updated);
      showToast({
        title: 'Connection verified',
        description: updated?.google_email
          ? `Confirmed active Google link for ${updated.google_email}.`
          : 'Your Google account connection is active.',
        variant: 'success',
      });
      return updated;
    } catch (err) {
      if (err?.errors?.status) {
        setStatusData(err.errors.status);
      }
      const message = resolveGoogleOAuthErrorMessage(err?.code, err?.message);
      setActionError({ code: err?.code || 'verify_failed', message });
      showToast({
        title: 'Connection verification failed',
        description: message,
        variant: 'error',
      });
      return null;
    } finally {
      setIsVerifying(false);
    }
  }, [isVerifying, showToast]);

  const disconnectAccount = useCallback(async () => {
    if (isDisconnecting) return false;
    setIsDisconnecting(true);
    setActionError(null);
    try {
      const updated = await googleIntegrationService.disconnectAccount();
      setStatusData(updated);
      showToast({
        title: 'Google account disconnected',
        description:
          'Your Google account was unlinked. Your MailGenius AI drafts, templates, and history were not affected.',
        variant: 'success',
      });
      return true;
    } catch (err) {
      const message = err?.message || 'Unable to disconnect your Google account.';
      setActionError({ code: err?.code || 'disconnect_failed', message });
      showToast({
        title: 'Disconnect failed',
        description: message,
        variant: 'error',
      });
      return false;
    } finally {
      setIsDisconnecting(false);
    }
  }, [isDisconnecting, showToast]);

  const clearActionError = useCallback(() => {
    setActionError(null);
  }, []);

  return {
    status: statusData,
    isLoading,
    loadError,
    actionError,
    isConnecting,
    isVerifying,
    isDisconnecting,
    refreshStatus: () => fetchStatus(),
    connectGoogle: () => startOAuthFlow('connect'),
    authorizeGmail: () => startOAuthFlow('authorize_gmail'),
    reauthorizeGoogle: () => startOAuthFlow('reauthorize'),
    switchGoogleAccount: () => startOAuthFlow('switch'),
    verifyConnection,
    disconnectAccount,
    clearActionError,
  };
}
