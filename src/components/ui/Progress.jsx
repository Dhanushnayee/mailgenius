import { cn } from '@/utils/cn';

const BAR_TONES = {
  primary: 'bg-[var(--color-primary)]',
  success: 'bg-[var(--color-success)]',
  warning: 'bg-[var(--color-warning)]',
  error: 'bg-[var(--color-error)]',
  neutral: 'bg-[var(--color-text-muted)]',
};

/**
 * Accessible horizontal Progress bar with tabular numeric value readout.
 */
export default function Progress({
  value = 0,
  max = 100,
  label = '',
  valueText = '',
  tone = 'primary',
  size = 'sm',
  className,
}) {
  const safeMax = max > 0 ? max : 100;
  const clamped = Math.min(Math.max(Number(value) || 0, 0), safeMax);
  const percent = Math.round((clamped / safeMax) * 100);

  return (
    <div className={cn('space-y-1.5', className)}>
      {(label || valueText) && (
        <div className="flex items-baseline justify-between gap-2 text-xs">
          {label && <span className="font-medium text-[var(--color-text-secondary)]">{label}</span>}
          {valueText && (
            <span className="font-code shrink-0 text-[var(--color-text-muted)] tabular-nums">
              {valueText}
            </span>
          )}
        </div>
      )}
      <div
        role="progressbar"
        aria-label={label || 'Progress'}
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={safeMax}
        aria-valuetext={valueText || `${percent}%`}
        className={cn(
          'w-full overflow-hidden rounded-full bg-[var(--color-surface-subtle)]',
          size === 'md' ? 'h-2.5' : 'h-1.5',
        )}
      >
        <div
          style={{ width: `${percent}%` }}
          className={cn(
            'h-full rounded-full transition-[width] duration-[var(--duration-base)] ease-[var(--ease-standard)]',
            BAR_TONES[tone] || BAR_TONES.primary,
          )}
        />
      </div>
    </div>
  );
}
