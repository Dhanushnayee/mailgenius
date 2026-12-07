import { useCallback, useEffect, useRef, useState } from 'react';
import { aiSubjectService } from '@/services/aiSubjectService';

function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `subj_${crypto.randomUUID()}`;
  }
  return `subj_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export function useSubjectGeneration() {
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

  const generateSubjects = useCallback(async (payload) => {
    if (inFlightRef.current) return null;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    inFlightRef.current = true;
    const seq = ++seqRef.current;

    setLoading(true);
    setError(null);

    try {
      const response = await aiSubjectService.generateSubjects(payload, {
        idempotencyKey: createIdempotencyKey(),
        signal: controller.signal,
      });
      if (seq !== seqRef.current) return null;
      const data = response?.data || null;
      setResult(data);
      return data;
    } catch (err) {
      if (seq !== seqRef.current) return null;
      if (err?.code === 'ERR_CANCELED' || err?.name === 'AbortError' || err?.name === 'CanceledError') {
        return null;
      }
      const status = err?.status || err?.response?.status;
      setError({
        code: err?.errors?.code || err?.code || 'ai_error',
        message:
          status === 401
            ? 'Your session has expired. Please sign in again.'
            : err?.message || 'Unable to generate subject lines right now. Your email body is preserved.',
        retryable: status !== 400 && status !== 401 && status !== 403,
        status: status || 500,
      });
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

  return { loading, result, error, generateSubjects, cancel, reset };
}
