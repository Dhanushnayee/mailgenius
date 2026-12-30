import { cn } from '@/utils/cn';

/**
 * Geometric MailGenius AI monogram mark — clean folded envelope forming an "M".
 */
export default function BrandMark({ size = 'md', className }) {
  const sizes = {
    sm: 'h-7 w-7 rounded-[7px]',
    md: 'h-8 w-8 rounded-[8px]',
    lg: 'h-10 w-10 rounded-[10px]',
  };

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center bg-[var(--color-primary)] text-[var(--color-primary-foreground)] select-none',
        sizes[size] || sizes.md,
        className,
      )}
      aria-hidden="true"
    >
      <svg viewBox="0 0 24 24" fill="none" className="h-[58%] w-[58%]" stroke="currentColor">
        <rect x="2.75" y="4.75" width="18.5" height="14.5" rx="2.5" strokeWidth="1.9" />
        <path
          d="M3.75 7.25L12 13.15L20.25 7.25"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </span>
  );
}
