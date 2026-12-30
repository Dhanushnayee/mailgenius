import { useCallback, useEffect, useRef, useState } from 'react';
import { aiWritingService } from '@/services/aiWritingService';

function generateIdempotencyKey(tool) {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `mg-writ-${tool}-${crypto.randomUUID()}`;
  }
  return `mg-writ-${tool}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function normalizeError(err) {
  if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED') {
    return null;
  }
  const status = err?.status || err?.response?.status || null;
  if (status === 401) {
    return {
      message: 'Your session has expired. Please sign in again to continue using AI writing tools.',
      code: 'authentication_expired',
      status: 401,
    };
  }
  if (err?.code === 'ECONNABORTED' || String(err?.message || '').toLowerCase().includes('timeout')) {
    return {
      message: 'The AI writing request timed out. Your original email is safe — please retry.',
      code: 'ai_timeout',
      status: 504,
    };
  }
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return {
      message: 'You appear to be offline. Reconnect to the internet and try again.',
      code: 'network_offline',
      status: 0,
    };
  }
  return {
    message: err?.message || 'Unable to process the email improvement request right now.',
    code: err?.errors?.code || err?.code || null,
    retryAfterSeconds: err?.errors?.retry_after_seconds ?? null,
    fieldErrors: err?.errors || null,
    status,
  };
}

const SERVICE_CALL_BY_TOOL = {
  rewrite: (payload, opts) => aiWritingService.rewriteEmail(payload, opts),
  grammar: (payload, opts) => aiWritingService.correctGrammar(payload, opts),
  tone: (payload, opts) => aiWritingService.adjustTone(payload, opts),
  shorten: (payload, opts) => aiWritingService.shortenEmail(payload, opts),
  expand: (payload, opts) => aiWritingService.expandEmail(payload, opts),
  improve: (payload, opts) => aiWritingService.improveWriting(payload, opts),
};

/**
 * Reusable hook managing Phase 11 AI writing improvement requests, duplicate
 * submission protection, AbortController cancellation, and request-sequence safety.
 */
export function useAIWritingTool() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [lastRequestMeta, setLastRequestMeta] = useState(null);

  const abortRef = useRef(null);
  const inFlightRef = useRef(false);
  const requestSeqRef = useRef(0);

  const cancel = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    inFlightRef.current = false;
    setLoading(false);
  }, []);

  useEffect(() => () => {
    if (abortRef.current) {
      abortRef.current.abort();
    }
  }, []);

  const runTool = useCallback(
    async ({ tool, payload, sourceSnapshot = null, editorRevision = null, forceNewKey = true }) => {
      const handler = SERVICE_CALL_BY_TOOL[tool];
      if (!handler) {
        const unsupported = {
          message: `Unsupported writing tool '${tool}'.`,
          code: 'unsupported_operation',
        };
        setError(unsupported);
        return null;
      }

      if (inFlightRef.current) {
        return null;
      }

      if (abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      abortRef.current = controller;
      inFlightRef.current = true;
      const seq = ++requestSeqRef.current;

      const idempotencyKey = forceNewKey ? generateIdempotencyKey(tool) : '';

      setLoading(true);
      setError(null);

      try {
        const response = await handler(payload, {
          idempotencyKey,
          signal: controller.signal,
        });
        if (seq !== requestSeqRef.current) {
          return null;
        }
        const data = response?.data || null;
        if (!data || !data.improved_text) {
          const invalidErr = {
            message: 'The AI service returned an unexpected response. Your original content was preserved.',
            code: 'ai_invalid_response',
          };
          setError(invalidErr);
          return null;
        }
        setResult(data);
        setLastRequestMeta({
          tool,
          payload,
          sourceSnapshot: sourceSnapshot ?? payload.email_text ?? '',
          editorRevision,
          completedAt: new Date().toISOString(),
        });
        return data;
      } catch (err) {
        if (seq !== requestSeqRef.current) {
          return null;
        }
        const normalized = normalizeError(err);
        if (normalized) {
          setError(normalized);
        }
        return null;
      } finally {
        if (seq === requestSeqRef.current) {
          inFlightRef.current = false;
          abortRef.current = null;
          setLoading(false);
        }
      }
    },
    [],
  );

  const reset = useCallback(() => {
    cancel();
    setResult(null);
    setError(null);
    setLastRequestMeta(null);
  }, [cancel]);

  return {
    loading,
    error,
    result,
    lastRequestMeta,
    runTool,
    cancel,
    reset,
    clearError: () => setError(null),
  };
}

export default useAIWritingTool;
