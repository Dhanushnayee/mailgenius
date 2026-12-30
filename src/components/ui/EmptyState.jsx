import { cn } from '@/utils/cn';

/**
 * Compact, honest EmptyState explaining why no data is shown yet and offering a clear next step.
 */
export default function EmptyState({
  icon: Icon = null,
  title,
  description = '',
  action = null,
  secondaryAction = null,
  compact = false,
  className,
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center text-center',
        compact ? 'px-4 py-7' : 'px-6 py-11',
        className,
      )}
    >
      {Icon && (
        <span
          aria-hidden="true"
          className={cn(
            'mb-3 inline-flex items-center justify-center rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]',
            compact ? 'h-10 w-10' : 'h-11 w-11',
          )}
        >
          <Icon className={compact ? 'h-4.5 w-4.5' : 'h-5 w-5'} strokeWidth={1.6} />
        </span>
      )}
      {title && (
        <h3 className="text-[15px] font-semibold text-[var(--color-text-primary)]">{title}</h3>
      )}
      {description && (
        <p className="mt-1.5 max-w-sm text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
          {description}
        </p>
      )}
      {(action || secondaryAction) && (
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}
