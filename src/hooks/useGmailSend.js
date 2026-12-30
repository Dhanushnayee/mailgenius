import { useCallback, useEffect, useRef, useState } from 'react';
import { gmailService } from '@/services/gmailService';
import { googleIntegrationService } from '@/services/googleIntegrationService';
import {
  GMAIL_SEND_DEFAULT_LIMITS,
  SEND_ACCEPTED_MESSAGE,
  generateSendIdempotencyKey,
  resolveGmailSendErrorMessage,
} from '@/constants/gmailSend';
import { resolveGoogleOAuthErrorMessage } from '@/constants/googleIntegration';

/**
 * Manages Phase 16 Gmail sending readiness, incremental OAuth authorization handoff,
 * validated preview, idempotency-key lifecycle, double-click submission locking,
 * sending progress, uncertain-outcome reconciliation, and retry orchestration.
 *
 * Security invariants:
 * - Never sends automatically after OAuth return or AI generation.
 * - Never auto-resends on ambiguous timeout/network failures.
 * - Preserves pending draft content on authorization redirects, cancellations, and errors.
 */
export function useGmailSend({
  draftId = null,
  oauthStatusParam = '',
  oauthErrorParam = '',
  onClearOAuthParams = null,
  onSendAccepted = null,
} = {}) {
  const [readiness, setReadiness] = useState(null);
  const [readinessLoading, setReadinessLoading] = useState(false);

  const [oauthBanner, setOauthBanner] = useState(null);
  const [authorizing, setAuthorizing] = useState(false);
  const [authDialogOpen, setAuthDialogOpen] = useState(false);
  const [authDialogReason, setAuthDialogReason] = useState('gmail_send_scope_required');

  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewData, setPreviewData] = useState(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [pendingPayload, setPendingPayload] = useState(null);

  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState(null);
  const [lastAttempt, setLastAttempt] = useState(null);
  const [resultDialogOpen, setResultDialogOpen] = useState(false);
  const [resultMessage, setResultMessage] = useState('');
  const [reconciling, setReconciling] = useState(false);
  const [reconciliationMessage, setReconciliationMessage] = useState('');

  // Atomic double-click lock & per-confirmation idempotency key
  const sendingLockRef = useRef(false);
  const idempotencyKeyRef = useRef(null);
  const retriedFromAttemptIdRef = useRef(null);

  const refreshReadiness = useCallback(async ({ signal } = {}) => {
    if (typeof gmailService?.getSendReadiness !== 'function') {
      return null;
    }
    setReadinessLoading(true);
    try {
      const data = await gmailService.getSendReadiness({ signal });
      if (data && typeof data === 'object') {
        setReadiness(data);
        return data;
      }
      return null;
    } catch {
      // Non-blocking on initial mount so local draft editing always remains available
      return null;
    } finally {
      setReadinessLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    refreshReadiness({ signal: controller.signal });
    return () => controller.abort();
  }, [refreshReadiness]);

  // Process post-OAuth callback banner cleanly WITHOUT EVER auto-sending!
  useEffect(() => {
    if (!oauthStatusParam) return;

    if (oauthStatusParam === 'gmail_send_authorized') {
      setOauthBanner({
        variant: 'success',
        title: 'Gmail sending authorized',
        description:
          'Your draft was preserved. Review your email and click Send again to confirm and send — MailGenius AI never sends automatically after authorization.',
      });
      refreshReadiness();
    } else if (oauthStatusParam === 'connected' || oauthStatusParam === 'reauthorized') {
      setOauthBanner({
        variant: 'info',
        title: 'Google account connected',
        description:
          'Your draft was preserved. Click Send to review and authorize Gmail sending if prompted.',
      });
      refreshReadiness();
    } else if (oauthStatusParam === 'cancelled') {
      setOauthBanner({
        variant: 'warning',
        title: 'Authorization cancelled',
        description: resolveGoogleOAuthErrorMessage(
          oauthErrorParam,
          'Gmail sending authorization was cancelled. Your draft has been preserved safely.',
        ),
      });
    } else if (oauthStatusParam === 'error') {
      setOauthBanner({
        variant: 'error',
        title: 'Authorization did not complete',
        description: resolveGoogleOAuthErrorMessage(
          oauthErrorParam,
          'Could not complete Google authorization. Your draft has been preserved.',
        ),
      });
    }

    onClearOAuthParams?.();
  }, [oauthStatusParam, oauthErrorParam, onClearOAuthParams, refreshReadiness]);

  // Warn user before leaving/reloading browser tab while a real Gmail send is in flight
  useEffect(() => {
    if (!isSending || typeof window === 'undefined') return undefined;
    const handleBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [isSending]);

  const dismissOauthBanner = useCallback(() => {
    setOauthBanner(null);
  }, []);

  const clearSendError = useCallback(() => {
    setSendError(null);
  }, []);

  const startAuthorization = useCallback(
    async ({ mode = 'authorize_gmail_send', targetDraftId = null, ensureDraftSaved = null } = {}) => {
      setAuthorizing(true);
      setSendError(null);
      try {
        let preservedId = targetDraftId || draftId || null;
        if (!preservedId && typeof ensureDraftSaved === 'function') {
          try {
            const saved = await ensureDraftSaved();
            if (saved?.id) preservedId = saved.id;
          } catch {
            // Continue even if draft had nothing yet; caller handles validation
          }
        }
        const data = await googleIntegrationService.initiateConnect({
          mode,
          returnTarget: 'compose',
          draftId: preservedId,
        });
        if (data?.authorization_url && typeof window !== 'undefined') {
          window.location.assign(data.authorization_url);
        }
        return data;
      } catch (err) {
        const message = resolveGoogleOAuthErrorMessage(
          err?.errors?.code || err?.code,
          err?.message || 'Unable to start Google authorization. Your draft is preserved.',
        );
        setSendError({
          code: err?.errors?.code || err?.code || 'oauth_start_failed',
          message,
          retryable: true,
        });
        return null;
      } finally {
        setAuthorizing(false);
      }
    },
    [draftId],
  );

  /**
   * Step 1 when user clicks "Send": refresh readiness if missing, gate on Google connection
   * and incremental `gmail.send` scope, validate via backend preview, and open confirmation modal.
   */
  const requestSendPreview = useCallback(
    async (composePayload, { retriedFromAttemptId = null } = {}) => {
      if (sendingLockRef.current || isSending || previewLoading) return;

      setSendError(null);
      setReconciliationMessage('');
      setPreviewLoading(true);

      try {
        let currentReadiness = readiness;
        if (!currentReadiness) {
          currentReadiness = await refreshReadiness();
        }

        if (currentReadiness && !currentReadiness.send_enabled) {
          setSendError({
            code: 'gmail_send_disabled',
            message: resolveGmailSendErrorMessage('gmail_send_disabled'),
            retryable: false,
          });
          return;
        }

        if (
          currentReadiness &&
          (!currentReadiness.connected ||
            currentReadiness.requires_reauthorization ||
            !currentReadiness.gmail_send_authorized)
        ) {
          setAuthDialogReason(
            currentReadiness.reason_code ||
              (!currentReadiness.connected
                ? 'gmail_connection_required'
                : currentReadiness.requires_reauthorization
                  ? 'gmail_reauthorization_required'
                  : 'gmail_send_scope_required'),
          );
          setAuthDialogOpen(true);
          return;
        }

        const previewResponse = await gmailService.previewSend(composePayload);
        const perm = previewResponse?.permission_status;
        if (previewResponse && previewResponse.can_send === false && perm) {
          setAuthDialogReason(
            perm.reason_code ||
              (!perm.connected
                ? 'gmail_connection_required'
                : perm.requires_reauthorization
                  ? 'gmail_reauthorization_required'
                  : 'gmail_send_scope_required'),
          );
          setAuthDialogOpen(true);
          return;
        }

        // Generate a fresh idempotency key for this user-reviewed confirmation session
        idempotencyKeyRef.current = generateSendIdempotencyKey(composePayload?.draft_id || draftId);
        retriedFromAttemptIdRef.current = retriedFromAttemptId || null;
        setPendingPayload(composePayload);
        setPreviewData(previewResponse);
        setConfirmOpen(true);
      } catch (err) {
        const code = err?.errors?.code || err?.code || 'preview_failed';
        if (
          code === 'gmail_connection_required' ||
          code === 'gmail_send_scope_required' ||
          code === 'gmail_reauthorization_required'
        ) {
          setAuthDialogReason(code);
          setAuthDialogOpen(true);
          return;
        }
        setSendError({
          code,
          message: resolveGmailSendErrorMessage(code, err?.message),
          fieldErrors: err?.errors || {},
          retryable: true,
        });
      } finally {
        setPreviewLoading(false);
      }
    },
    [draftId, isSending, previewLoading, readiness, refreshReadiness],
  );

  const closeConfirmDialog = useCallback(() => {
    if (sendingLockRef.current || isSending) return;
    setConfirmOpen(false);
  }, [isSending]);

  /**
   * Step 2 after explicit user click on "Confirm & Send".
   * Strictly protected by `sendingLockRef` and a single `idempotency_key`.
   */
  const confirmSend = useCallback(async () => {
    if (sendingLockRef.current || !pendingPayload) return null;
    sendingLockRef.current = true;
    setIsSending(true);
    setSendError(null);
    setReconciliationMessage('');

    const key =
      idempotencyKeyRef.current ||
      generateSendIdempotencyKey(pendingPayload?.draft_id || draftId);
    idempotencyKeyRef.current = key;

    const requestBody = {
      ...pendingPayload,
      idempotency_key: key,
      confirmed_by_user: true,
      ...(previewData?.preview?.draft_version !== null &&
      previewData?.preview?.draft_version !== undefined
        ? { expected_draft_version: previewData.preview.draft_version }
        : {}),
      ...(retriedFromAttemptIdRef.current
        ? { retried_from_attempt_id: retriedFromAttemptIdRef.current }
        : {}),
    };

    try {
      const response = await gmailService.sendEmail(requestBody);
      const attempt = response?.attempt || null;
      setConfirmOpen(false);
      setLastAttempt(attempt);

      if (attempt?.status === 'sent') {
        setResultMessage(SEND_ACCEPTED_MESSAGE);
        setResultDialogOpen(true);
        idempotencyKeyRef.current = null;
        retriedFromAttemptIdRef.current = null;
        onSendAccepted?.(attempt);
      } else if (
        attempt?.status === 'unknown' ||
        attempt?.status === 'pending_confirmation' ||
        response?.status === 202
      ) {
        setResultMessage(
          response?.message ||
            resolveGmailSendErrorMessage('gmail_send_outcome_uncertain'),
        );
        setResultDialogOpen(true);
        idempotencyKeyRef.current = null;
      } else {
        setResultMessage(
          attempt?.error_message ||
            response?.message ||
            resolveGmailSendErrorMessage(attempt?.error_code),
        );
        setResultDialogOpen(true);
      }
      return attempt;
    } catch (err) {
      const code = err?.errors?.code || err?.code || 'gmail_send_failed';
      const failedAttempt = err?.errors?.attempt || null;
      setConfirmOpen(false);

      if (
        code === 'gmail_connection_required' ||
        code === 'gmail_send_scope_required' ||
        code === 'gmail_reauthorization_required'
      ) {
        setAuthDialogReason(code);
        setAuthDialogOpen(true);
        idempotencyKeyRef.current = null;
        return null;
      }

      if (failedAttempt) {
        setLastAttempt(failedAttempt);
        setResultMessage(
          failedAttempt.error_message || resolveGmailSendErrorMessage(code, err?.message),
        );
        setResultDialogOpen(true);
        idempotencyKeyRef.current = null;
      } else {
        setSendError({
          code,
          message: resolveGmailSendErrorMessage(code, err?.message),
          fieldErrors: err?.errors || {},
          retryable: code !== 'gmail_send_disabled',
        });
        // Rotate key on definite client/validation error so user's corrected attempt is fresh
        if (err?.status && err.status >= 400 && err.status < 500 && err.status !== 409) {
          idempotencyKeyRef.current = null;
        }
      }
      return null;
    } finally {
      sendingLockRef.current = false;
      setIsSending(false);
    }
  }, [draftId, onSendAccepted, pendingPayload, previewData]);

  /**
   * Safe read-only reconciliation for uncertain (`unknown`) send outcomes.
   * NEVER triggers a second send.
   */
  const reconcileLastAttempt = useCallback(async () => {
    if (!lastAttempt?.id || reconciling) return null;
    setReconciling(true);
    setReconciliationMessage('');
    try {
      const res = await gmailService.reconcileSend(lastAttempt.id);
      if (res?.attempt) {
        setLastAttempt(res.attempt);
        if (res.attempt.status === 'sent') {
          setResultMessage(SEND_ACCEPTED_MESSAGE);
          onSendAccepted?.(res.attempt);
        }
      }
      setReconciliationMessage(res?.message || 'Status check completed.');
      return res;
    } catch (err) {
      setReconciliationMessage(
        err?.message || 'Unable to verify status right now. No duplicate email was sent.',
      );
      return null;
    } finally {
      setReconciling(false);
    }
  }, [lastAttempt?.id, onSendAccepted, reconciling]);

  const closeResultDialog = useCallback(() => {
    setResultDialogOpen(false);
    setReconciliationMessage('');
  }, []);

  const limits = readiness?.limits || GMAIL_SEND_DEFAULT_LIMITS;

  return {
    readiness,
    readinessLoading,
    refreshReadiness,
    limits,
    oauthBanner,
    dismissOauthBanner,
    authorizing,
    authDialogOpen,
    setAuthDialogOpen,
    authDialogReason,
    startAuthorization,
    previewLoading,
    previewData,
    confirmOpen,
    closeConfirmDialog,
    requestSendPreview,
    confirmSend,
    isSending,
    sendError,
    clearSendError,
    lastAttempt,
    resultDialogOpen,
    resultMessage,
    closeResultDialog,
    reconciling,
    reconciliationMessage,
    reconcileLastAttempt,
  };
}

export default useGmailSend;
