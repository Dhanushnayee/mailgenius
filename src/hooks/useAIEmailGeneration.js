import { useCallback, useRef, useState } from 'react';
import { aiEmailService } from '@/services/aiEmailService';

function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `egen-${crypto.randomUUID()}`;
  }
  return `egen-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function extractFriendlyError(err) {
  if (!err) return 'Unable to generate email content right now.';
  if (typeof err === 'string') return err;
  if (err.errors && typeof err.errors === 'object') {
    const firstField = Object.values(err.errors)[0];
    if (Array.isArray(firstField) && firstField[0]) {
      return String(firstField[0]);
    }
  }
  return err.message || 'Unable to generate email content right now.';
}

/**
 * State hook managing Phase 10 AI email generation, regeneration, and variation selection.
 */
export function useAIEmailGeneration({ onSuccess } = {}) {
  const [result, setResult] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState('');
  const [lastPayload, setLastPayload] = useState(null);
  const activeKeyRef = useRef('');

  const runGeneration = useCallback(
    async ({ mode = 'generate', payload, alternativeAngle = '' }) => {
      if (isGenerating) {
        return null;
      }
      setIsGenerating(true);
      setError('');

      const idempotencyKey = createIdempotencyKey();
      activeKeyRef.current = idempotencyKey;

      try {
        let response;
        if (mode === 'regenerate') {
          const regenPayload = {
            ...payload,
            parent_record_id: result?.generation_id || payload?.parent_record_id || null,
            ...(alternativeAngle ? { alternative_angle: alternativeAngle } : {}),
          };
          response = await aiEmailService.regenerateEmail(regenPayload, { idempotencyKey });
        } else {
          response = await aiEmailService.generateEmail(payload, { idempotencyKey });
        }

        const data = response?.data || null;
        if (!data || !Array.isArray(data.variations) || data.variations.length === 0) {
          throw new Error('The AI service did not return a usable email draft.');
        }

        setResult(data);
        setSelectedIndex(0);
        setLastPayload(payload);
        onSuccess?.(data);
        return data;
      } catch (err) {
        setError(extractFriendlyError(err));
        return null;
      } finally {
        setIsGenerating(false);
      }
    },
    [isGenerating, onSuccess, result?.generation_id],
  );

  const generate = useCallback(
    (payload) => runGeneration({ mode: 'generate', payload }),
    [runGeneration],
  );

  const regenerate = useCallback(
    (overridePayload = null, alternativeAngle = '') => {
      const targetPayload = overridePayload || lastPayload;
      if (!targetPayload) {
        setError('Provide email details before regenerating.');
        return Promise.resolve(null);
      }
      return runGeneration({
        mode: 'regenerate',
        payload: targetPayload,
        alternativeAngle,
      });
    },
    [lastPayload, runGeneration],
  );

  const reset = useCallback(() => {
    setResult(null);
    setSelectedIndex(0);
    setError('');
  }, []);

  const variations = result?.variations || [];
  const selectedVariation = variations[selectedIndex] || variations[0] || null;

  return {
    result,
    variations,
    selectedIndex,
    selectedVariation,
    setSelectedIndex,
    isGenerating,
    error,
    clearError: () => setError(''),
    generate,
    regenerate,
    reset,
  };
}

export default useAIEmailGeneration;
