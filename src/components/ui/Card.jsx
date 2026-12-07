import { cn } from '@/utils/cn';

const VARIANT_CLASSES = {
  default: 'bg-[var(--color-surface)] border border-[var(--color-border)]',
  subtle: 'bg-[var(--color-surface-subtle)] border border-[var(--color-border)]',
  interactive:
    'bg-[var(--color-surface)] border border-[var(--color-border)] transition-[border-color,box-shadow,background-color] duration-[var(--duration-fast)] hover:border-[var(--color-border-strong)] hover:shadow-[var(--shadow-sm)]',
  danger: 'bg-[var(--color-surface)] border border-[var(--color-error-border)]',
};

const PADDING_CLASSES = {
  none: '',
  sm: 'p-4',
  md: 'p-5',
  lg: 'p-6',
};

/**
 * Single-elevation flat Card primitive with hairline border separation.
 */
export function Card({ as: Component = 'div', variant = 'default', padding = 'none', className, children, ...rest }) {
  return (
    <Component
      className={cn(
        'min-w-0 rounded-[var(--radius-lg)]',
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.default,
        PADDING_CLASSES[padding] || '',
        className,
      )}
      {...rest}
    >
      {children}
    </Component>
  );
}

export function CardHeader({ className, children, action = null, ...rest }) {
  return (
    <div
      className={cn('flex items-start justify-between gap-4 px-5 pt-5 pb-3', className)}
      {...rest}
    >
      <div className="min-w-0 flex-1 space-y-1">{children}</div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function CardTitle({ as: Component = 'h3', className, children, ...rest }) {
  return (
    <Component className={cn('text-card-title text-[var(--color-text-primary)]', className)} {...rest}>
      {children}
    </Component>
  );
}

export function CardDescription({ className, children, ...rest }) {
  return (
    <p className={cn('text-[13px] leading-relaxed text-[var(--color-text-secondary)]', className)} {...rest}>
      {children}
    </p>
  );
}

export function CardContent({ className, children, ...rest }) {
  return (
    <div className={cn('px-5 pb-5', className)} {...rest}>
      {children}
    </div>
  );
}

export function CardFooter({ className, children, ...rest }) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border)] px-5 py-3.5',
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}

export default Card;
