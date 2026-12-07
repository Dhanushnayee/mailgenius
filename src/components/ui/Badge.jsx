import { cn } from '@/utils/cn';

const VARIANT_CLASSES = {
  neutral:
    'bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] border-[var(--color-border)]',
  brand:
    'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)] border-[var(--color-primary-soft-border)]',
  success:
    'bg-[var(--color-success-soft)] text-[var(--color-success-text)] border-[var(--color-success-border)]',
  warning:
    'bg-[var(--color-warning-soft)] text-[var(--color-warning-text)] border-[var(--color-warning-border)]',
  error:
    'bg-[var(--color-error-soft)] text-[var(--color-error-text)] border-[var(--color-error-border)]',
  info: 'bg-[var(--color-info-soft)] text-[var(--color-info-text)] border-[var(--color-info-border)]',
};

/**
 * Compact rounded-rect semantic status badge. Use sparingly for real states;
 * static metadata should use clean unboxed typography.
 */
export default function Badge({ variant = 'neutral', icon = null, children, className }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-[var(--radius-sm)] border px-2 py-0.5 text-xs font-medium whitespace-nowrap shrink-0 leading-4',
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.neutral,
        className,
      )}
    >
      {icon && (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {icon}
        </span>
      )}
      <span>{children}</span>
    </span>
  );
}
