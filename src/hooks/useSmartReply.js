import { useCallback, useEffect, useRef, useState } from 'react';
import { aiSmartReplyService } from '@/services/aiSmartReplyService';

function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `sr_${crypto.randomUUID()}`;
  }
  return `sr_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

function normalizePhase12Error(err, fallback) {
  if (err?.code === 'ERR_CANCELED' || err?.name === 'AbortError' || err?.name === 'CanceledError') {
    return null;
  }
  const status = err?.status || err?.response?.status;
  if (status === 401) {
    return {
      code: 'session_expired',
      message: 'Your session has expired. Please sign in again to continue using AI tools.',
      retryable: false,
      status: 401,
    };
  }
  if (status === 429) {
    return {
      code: err?.errors?.code || 'ai_rate_limited',
      message: err?.message || 'AI usage limit or rate limit reached. Please try again shortly.',
      retryable: true,
      status: 429,
    };
  }
  if (err?.code === 'ECONNABORTED' || err?.code === 'ai_timeout') {
    return {
      code: 'ai_timeout',
      message: 'The AI request timed out. Your email input was preserved — please try again.',
      retryable: true,
      status: 504,
    };
  }
  return {
    code: err?.errors?.code || err?.code || 'ai_error',
    message: err?.message || fallback,
    retryable: status !== 400 && status !== 403,
    status: status || 500,
    fieldErrors: err?.errors && typeof err.errors === 'object' ? err.errors : null,
  };
}

export function useSmartReply() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const abortRef = useRef(null);
  const seqRef = useRef(0);
  const inFlightRef = useRef(false);

  useEffect(
    () => () => {
      abortRef.current?.abort();
    },
    [],
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    inFlightRef.current = false;
    setLoading(false);
  }, []);

  const generate = useCallback(async (payload, { freshKey = true } = {}) => {
    if (inFlightRef.current) return null;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    inFlightRef.current = true;
    const seq = ++seqRef.current;

    setLoading(true);
    setError(null);

    try {
      const response = await aiSmartReplyService.generateReplies(payload, {
        idempotencyKey: freshKey ? createIdempotencyKey() : '',
        signal: controller.signal,
      });
      if (seq !== seqRef.current) return null;
      const data = response?.data || null;
      setResult(data);
      return data;
    } catch (err) {
      if (seq !== seqRef.current) return null;
      const normalized = normalizePhase12Error(
        err,
        'Unable to generate smart replies right now. Your original email is preserved.',
      );
      if (normalized) setError(normalized);
      return null;
    } finally {
      if (seq === seqRef.current) {
        inFlightRef.current = false;
        setLoading(false);
      }
    }
  }, []);

  const reset = useCallback(() => {
    cancel();
    setResult(null);
    setError(null);
  }, [cancel]);

  return { loading, result, error, generate, cancel, reset };
}
