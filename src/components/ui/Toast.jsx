import { createPortal } from 'react-dom';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '@/utils/cn';

const VARIANT_META = {
  info: {
    icon: Info,
    iconClass: 'text-[var(--color-info-text)]',
    borderClass: 'border-[var(--color-info-border)]',
  },
  success: {
    icon: CheckCircle2,
    iconClass: 'text-[var(--color-success-text)]',
    borderClass: 'border-[var(--color-success-border)]',
  },
  warning: {
    icon: AlertTriangle,
    iconClass: 'text-[var(--color-warning-text)]',
    borderClass: 'border-[var(--color-warning-border)]',
  },
  error: {
    icon: AlertCircle,
    iconClass: 'text-[var(--color-error-text)]',
    borderClass: 'border-[var(--color-error-border)]',
  },
};

/**
 * Portal-rendered Toast notification stack (bottom-right on desktop, bottom-center on mobile).
 */
export default function ToastViewport({ toasts = [], onDismiss }) {
  if (toasts.length === 0 || typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <div
      aria-label="Notifications"
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-4 left-4 z-[var(--z-toast)] flex flex-col items-end gap-2 sm:left-auto sm:w-[360px]"
    >
      {toasts.map((toast) => {
        const meta = VARIANT_META[toast.variant] || VARIANT_META.info;
        const Icon = meta.icon;

        return (
          <div
            key={toast.id}
            role={toast.variant === 'error' ? 'alert' : 'status'}
            className={cn(
              'pointer-events-auto flex w-full items-start gap-3 rounded-[var(--radius-lg)] border bg-[var(--color-surface-elevated)] p-3.5 shadow-[var(--shadow-md)]',
              meta.borderClass,
            )}
          >
            <Icon
              className={cn('mt-0.5 h-4 w-4 shrink-0', meta.iconClass)}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1 space-y-0.5">
              {toast.title && (
                <p className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                  {toast.title}
                </p>
              )}
              {toast.description && (
                <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                  {toast.description}
                </p>
              )}
              {toast.action && (
                <button
                  type="button"
                  onClick={() => {
                    toast.action.onClick?.();
                    onDismiss?.(toast.id);
                  }}
                  className="mt-1 inline-flex text-xs font-semibold text-[var(--color-primary-soft-text)] hover:underline"
                >
                  {toast.action.label}
                </button>
              )}
            </div>
            <button
              type="button"
              onClick={() => onDismiss?.(toast.id)}
              aria-label="Dismiss notification"
              className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>,
    document.body,
  );
}
