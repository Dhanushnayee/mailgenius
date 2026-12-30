import { forwardRef } from 'react';
import { Link } from 'react-router-dom';
import { cn } from '@/utils/cn';
import Spinner from '@/components/ui/Spinner';

const VARIANT_CLASSES = {
  primary:
    'bg-[var(--color-primary)] text-[var(--color-primary-foreground)] border border-transparent hover:bg-[var(--color-primary-hover)] active:bg-[var(--color-primary-active)] shadow-[var(--shadow-xs)]',
  secondary:
    'bg-[var(--color-secondary)] text-[var(--color-secondary-foreground)] border border-transparent hover:bg-[var(--color-secondary-hover)]',
  outline:
    'bg-[var(--color-surface)] text-[var(--color-text-primary)] border border-[var(--color-border-strong)] hover:bg-[var(--color-surface-hover)] shadow-[var(--shadow-xs)]',
  ghost:
    'bg-transparent text-[var(--color-text-secondary)] border border-transparent hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
  destructive:
    'bg-[var(--color-error)] text-[var(--color-error-foreground)] border border-transparent hover:bg-[var(--color-error-hover)] shadow-[var(--shadow-xs)]',
  'destructive-outline':
    'bg-transparent text-[var(--color-error-text)] border border-[var(--color-error-border)] hover:bg-[var(--color-error-soft)]',
};

const SIZE_CLASSES = {
  sm: 'h-8 px-3 text-[13px] gap-1.5 rounded-[var(--radius-md)]',
  md: 'h-10 px-4 text-sm gap-2 rounded-[var(--radius-md)]',
  lg: 'h-11 px-5 text-sm gap-2 rounded-[var(--radius-md)]',
  icon: 'h-9 w-9 p-0 rounded-[var(--radius-md)]',
  'icon-sm': 'h-8 w-8 p-0 rounded-[var(--radius-md)]',
  'icon-lg': 'h-10 w-10 p-0 rounded-[var(--radius-md)]',
};

/**
 * Reusable Button supporting variants, consistent control heights, loading state,
 * icon-only mode, and optional React Router `to` navigation.
 */
const Button = forwardRef(function Button(
  {
    variant = 'primary',
    size = 'md',
    type = 'button',
    loading = false,
    disabled = false,
    fullWidth = false,
    leftIcon = null,
    rightIcon = null,
    to = null,
    href = null,
    className,
    children,
    onClick,
    ...rest
  },
  ref,
) {
  const isDisabled = disabled || loading;

  const classes = cn(
    'inline-flex items-center justify-center font-medium whitespace-nowrap shrink-0 select-none',
    'transition-[background-color,border-color,color,box-shadow,transform] duration-[var(--duration-fast)] ease-[var(--ease-standard)]',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
    isDisabled && 'pointer-events-none opacity-50 cursor-not-allowed',
    fullWidth && 'w-full',
    VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
    SIZE_CLASSES[size] || SIZE_CLASSES.md,
    className,
  );

  const content = (
    <>
      {loading ? (
        <Spinner size={size === 'sm' || size === 'icon-sm' ? 'xs' : 'sm'} inline />
      ) : (
        leftIcon && (
          <span className="inline-flex shrink-0 items-center" aria-hidden="true">
            {leftIcon}
          </span>
        )
      )}
      {children}
      {!loading && rightIcon && (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {rightIcon}
        </span>
      )}
    </>
  );

  if (to && !isDisabled) {
    return (
      <Link ref={ref} to={to} className={classes} {...rest}>
        {content}
      </Link>
    );
  }

  if (href && !isDisabled) {
    return (
      <a ref={ref} href={href} className={classes} {...rest}>
        {content}
      </a>
    );
  }

  return (
    <button
      ref={ref}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      onClick={onClick}
      className={classes}
      {...rest}
    >
      {content}
    </button>
  );
});

export default Button;
