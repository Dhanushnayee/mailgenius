import { cn } from '@/utils/cn';

const SIZE_CLASSES = {
  xs: 'h-3.5 w-3.5 border-[1.75px]',
  sm: 'h-4 w-4 border-2',
  md: 'h-5 w-5 border-2',
  lg: 'h-7 w-7 border-[2.5px]',
};

/**
 * Accessible loading indicator inheriting current text color or primary token.
 */
export default function Spinner({ size = 'sm', label = 'Loading', className, inline = false }) {
  return (
    <span
      role="status"
      aria-live="polite"
      className={cn(inline ? 'inline-flex items-center' : 'flex items-center justify-center')}
    >
      <span
        aria-hidden="true"
        className={cn(
          'inline-block animate-spin rounded-full border-current border-t-transparent',
          SIZE_CLASSES[size] || SIZE_CLASSES.sm,
          className,
        )}
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}
