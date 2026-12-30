import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ToastContext } from '@/context/contexts';
import ToastViewport from '@/components/ui/Toast';

const MAX_TOASTS = 3;
let toastCounter = 0;

/**
 * Manages stacked in-app toast notifications for real local UI feedback.
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const timersRef = useRef(new Map());

  const dismissToast = useCallback((id) => {
    const timer = timersRef.current.get(id);
    if (timer) {
      window.clearTimeout(timer);
      timersRef.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const showToast = useCallback(
    ({ title, description = '', variant = 'info', duration, action = null }) => {
      toastCounter += 1;
      const id = `mg-toast-${toastCounter}`;
      const effectiveDuration =
        typeof duration === 'number' ? duration : variant === 'error' ? 0 : 4000;

      setToasts((prev) => {
        const next = [...prev, { id, title, description, variant, action }];
        if (next.length > MAX_TOASTS) {
          const evicted = next.slice(0, next.length - MAX_TOASTS);
          evicted.forEach((item) => {
            const timer = timersRef.current.get(item.id);
            if (timer) {
              window.clearTimeout(timer);
              timersRef.current.delete(item.id);
            }
          });
          return next.slice(next.length - MAX_TOASTS);
        }
        return next;
      });

      if (effectiveDuration > 0) {
        const timer = window.setTimeout(() => {
          dismissToast(id);
        }, effectiveDuration);
        timersRef.current.set(id, timer);
      }

      return id;
    },
    [dismissToast],
  );

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
      timers.clear();
    };
  }, []);

  const value = useMemo(
    () => ({
      toasts,
      showToast,
      dismissToast,
    }),
    [toasts, showToast, dismissToast],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismissToast} />
    </ToastContext.Provider>
  );
}
