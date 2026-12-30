import { cn } from '@/utils/cn';

/**
 * Layout-matched loading Skeleton placeholder respecting prefers-reduced-motion.
 */
export default function Skeleton({ className, rounded = 'md' }) {
  const radiusMap = {
    sm: 'rounded-[var(--radius-sm)]',
    md: 'rounded-[var(--radius-md)]',
    lg: 'rounded-[var(--radius-lg)]',
    full: 'rounded-full',
  };

  return (
    <div
      aria-hidden="true"
      className={cn(
        'animate-pulse bg-[var(--color-surface-subtle)]',
        radiusMap[rounded] || radiusMap.md,
        className,
      )}
    />
  );
}
