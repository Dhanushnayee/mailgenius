import { cn } from '@/utils/cn';

/**
 * Clean section-level heading with optional supporting copy and right-aligned action.
 */
export default function SectionHeader({
  title,
  description = '',
  action = null,
  as: Component = 'h2',
  headingId,
  className,
}) {
  return (
    <div className={cn('mb-3.5 flex flex-wrap items-end justify-between gap-3', className)}>
      <div className="min-w-0 flex-1 space-y-0.5">
        <Component
          id={headingId}
          className="text-section-title text-[var(--color-text-primary)]"
        >
          {title}
        </Component>
        {description && (
          <p className="text-[13px] text-[var(--color-text-secondary)]">{description}</p>
        )}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}
