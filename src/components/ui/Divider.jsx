import { cn } from '@/utils/cn';

/**
 * Subtle 1px hairline divider supporting horizontal (with optional text label) and vertical orientation.
 */
export default function Divider({ orientation = 'horizontal', label = '', className }) {
  if (orientation === 'vertical') {
    return (
      <span
        role="separator"
        aria-orientation="vertical"
        className={cn('inline-block h-5 w-px shrink-0 bg-[var(--color-border)]', className)}
      />
    );
  }

  if (label) {
    return (
      <div
        role="separator"
        aria-orientation="horizontal"
        className={cn('flex items-center gap-3 text-xs text-[var(--color-text-muted)]', className)}
      >
        <span className="h-px flex-1 bg-[var(--color-border)]" aria-hidden="true" />
        <span className="shrink-0">{label}</span>
        <span className="h-px flex-1 bg-[var(--color-border)]" aria-hidden="true" />
      </div>
    );
  }

  return (
    <hr
      className={cn('h-px w-full border-0 bg-[var(--color-border)]', className)}
    />
  );
}
