import { AlertCircle, CheckCircle2, Info } from 'lucide-react';
import { cn } from '@/utils/cn';

const VARIANT_STYLES = {
  error: {
    container:
      'border-[var(--color-error-border)] bg-[var(--color-error-soft)] text-[var(--color-error-text)]',
    Icon: AlertCircle,
    role: 'alert',
  },
  success: {
    container:
      'border-[var(--color-success-border)] bg-[var(--color-success-soft)] text-[var(--color-success-text)]',
    Icon: CheckCircle2,
    role: 'status',
  },
  info: {
    container:
      'border-[var(--color-info-border)] bg-[var(--color-info-soft)] text-[var(--color-info-text)]',
    Icon: Info,
    role: 'status',
  },
};

/**
 * Accessible inline alert banner for authentication forms.
 */
export default function AuthStatusBanner({ variant = 'error', title = '', message = '', action = null, className }) {
  if (!message && !title) {
    return null;
  }
  const style = VARIANT_STYLES[variant] || VARIANT_STYLES.error;
  const Icon = style.Icon;

  return (
    <div
      role={style.role}
      aria-live={style.role === 'alert' ? 'assertive' : 'polite'}
      className={cn(
        'flex items-start gap-2.5 rounded-[var(--radius-md)] border px-3.5 py-2.5 text-[13px] leading-relaxed',
        style.container,
        className,
      )}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.9} aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {message && <p>{message}</p>}
        {action && <div className="pt-1">{action}</div>}
      </div>
    </div>
  );
}
