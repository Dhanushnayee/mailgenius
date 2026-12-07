import { useCallback, useEffect, useRef, useState } from 'react';
import { emailService } from '@/services/emailService';

function serializePayload(payload) {
  return JSON.stringify({
    from_email: payload.from_email || '',
    to_recipients: payload.to_recipients || [],
    cc_recipients: payload.cc_recipients || [],
    bcc_recipients: payload.bcc_recipients || [],
    subject: payload.subject || '',
    body_html: payload.body_html || '',
    status: payload.status || 'draft',
    is_starred: Boolean(payload.is_starred),
  });
}

function hasAnyDraftContent(payload) {
  return Boolean(
    (payload.subject || '').trim() ||
      (payload.to_recipients || []).length > 0 ||
      (payload.cc_recipients || []).length > 0 ||
      (payload.bcc_recipients || []).length > 0 ||
      (payload.body_text || '').trim(),
  );
}

/**
 * Debounced single-flight autosave manager for email drafts.
 * Guarantees rapid edits never spawn duplicate POST /emails/drafts/ requests before
 * the initial draft UUID is returned, and tracks clear Saving / Saved / Save Failed states.
 */
export function useDraftAutosave({
  draftId,
  payload,
  enabled = true,
  delayMs = 1200,
  onSaved,
}) {
  const [saveStatus, setSaveStatus] = useState(draftId ? 'saved' : 'idle');
  const [lastSavedAt, setLastSavedAt] = useState(null);
  const [saveError, setSaveError] = useState('');

  const activeDraftIdRef = useRef(draftId || null);
  const lastSavedSignatureRef = useRef(draftId ? serializePayload(payload) : '');
  const latestPayloadRef = useRef(payload);
  const inFlightRef = useRef(false);
  const queuedAfterFlightRef = useRef(false);
  const onSavedRef = useRef(onSaved);

  useEffect(() => {
    onSavedRef.current = onSaved;
  }, [onSaved]);

  useEffect(() => {
    latestPayloadRef.current = payload;
  }, [payload]);

  useEffect(() => {
    activeDraftIdRef.current = draftId || null;
  }, [draftId]);

  const performSave = useCallback(async ({ force = false, overridePayload = null } = {}) => {
    const candidate = overridePayload || latestPayloadRef.current;
    const signature = serializePayload(candidate);

    if (!force && signature === lastSavedSignatureRef.current) {
      return null;
    }
    if (!force && !activeDraftIdRef.current && !hasAnyDraftContent(candidate)) {
      return null;
    }

    // Single-flight guard prevents duplicate POST creation while an initial save is in flight
    if (inFlightRef.current) {
      queuedAfterFlightRef.current = true;
      return null;
    }

    inFlightRef.current = true;
    setSaveStatus('saving');
    setSaveError('');

    const apiPayload = {
      from_email: candidate.from_email || '',
      to_recipients: candidate.to_recipients || [],
      cc_recipients: candidate.cc_recipients || [],
      bcc_recipients: candidate.bcc_recipients || [],
      subject: candidate.subject || '',
      body_html: candidate.body_html || '',
      status: candidate.status || 'draft',
      is_starred: Boolean(candidate.is_starred),
    };

    try {
      const response = activeDraftIdRef.current
        ? await emailService.updateDraft(activeDraftIdRef.current, apiPayload)
        : await emailService.createDraft(apiPayload);

      const savedDraft = response?.data?.draft;
      if (savedDraft?.id) {
        activeDraftIdRef.current = savedDraft.id;
      }
      lastSavedSignatureRef.current = signature;
      setSaveStatus('saved');
      setLastSavedAt(savedDraft?.updated_at || new Date().toISOString());
      setSaveError('');
      onSavedRef.current?.(savedDraft);
      return savedDraft;
    } catch (err) {
      setSaveStatus('error');
      setSaveError(err?.message || 'Unable to save draft automatically.');
      throw err;
    } finally {
      inFlightRef.current = false;
      if (queuedAfterFlightRef.current) {
        queuedAfterFlightRef.current = false;
        const currentSig = serializePayload(latestPayloadRef.current);
        if (currentSig !== lastSavedSignatureRef.current) {
          performSave({ force: false }).catch(() => {});
        }
      }
    }
  }, []);

  const currentSignature = serializePayload(payload);
  const isDirty = currentSignature !== lastSavedSignatureRef.current &&
    (Boolean(activeDraftIdRef.current) || hasAnyDraftContent(payload));

  // Trigger debounced autosave whenever content becomes dirty
  useEffect(() => {
    if (!enabled || !isDirty) {
      return undefined;
    }
    setSaveStatus((prev) => (prev === 'saving' ? prev : 'dirty'));

    const timer = window.setTimeout(() => {
      performSave({ force: false }).catch(() => {
        // Error state already captured in saveStatus/saveError
      });
    }, delayMs);

    return () => window.clearTimeout(timer);
  }, [enabled, isDirty, currentSignature, delayMs, performSave]);

  // Warn user before leaving tab if there are unsaved changes
  useEffect(() => {
    if (!isDirty && saveStatus !== 'saving') {
      return undefined;
    }
    const handleBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [isDirty, saveStatus]);

  const markSynced = useCallback((syncedDraft, syncedPayload) => {
    activeDraftIdRef.current = syncedDraft?.id || null;
    lastSavedSignatureRef.current = syncedPayload ? serializePayload(syncedPayload) : '';
    setSaveStatus(syncedDraft?.id ? 'saved' : 'idle');
    setLastSavedAt(syncedDraft?.updated_at || null);
    setSaveError('');
  }, []);

  return {
    saveStatus,
    isDirty,
    lastSavedAt,
    saveError,
    saveNow: performSave,
    markSynced,
  };
}

export default useDraftAutosave;
