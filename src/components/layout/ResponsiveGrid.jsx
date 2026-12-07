import { cn } from '@/utils/cn';

const COLS_MAP = {
  1: 'grid-cols-1',
  2: 'grid-cols-1 md:grid-cols-2',
  3: 'grid-cols-1 sm:grid-cols-2 xl:grid-cols-3',
  4: 'grid-cols-1 sm:grid-cols-2 xl:grid-cols-4',
};

const GAP_MAP = {
  sm: 'gap-4',
  md: 'gap-5',
  lg: 'gap-6',
};

/**
 * Standardized responsive grid wrapper enforcing uniform spacing tokens.
 */
export default function ResponsiveGrid({ cols = 3, gap = 'md', className, children, ...rest }) {
  return (
    <div
      className={cn(
        'grid min-w-0',
        COLS_MAP[cols] || COLS_MAP[3],
        GAP_MAP[gap] || GAP_MAP.md,
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
