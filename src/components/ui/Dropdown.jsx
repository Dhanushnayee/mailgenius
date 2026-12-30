import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { cn } from '@/utils/cn';

/**
 * Accessible Dropdown menu / popover with click-outside dismiss, Escape key,
 * and ArrowUp/ArrowDown/Home/End keyboard navigation.
 */
export function Dropdown({
  trigger,
  align = 'right',
  widthClass = 'w-60',
  label = 'Menu',
  role = 'menu',
  children,
  className,
  panelClassName,
}) {
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const rootRef = useRef(null);
  const panelRef = useRef(null);
  const triggerWrapRef = useRef(null);

  const close = useCallback((restoreFocus = false) => {
    setOpen(false);
    if (restoreFocus) {
      const btn = triggerWrapRef.current?.querySelector('button, a, [tabindex]');
      btn?.focus();
    }
  }, []);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    const handlePointerDown = (event) => {
      if (rootRef.current && !rootRef.current.contains(event.target)) {
        close(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        close(true);
        return;
      }

      if (role !== 'menu' || !panelRef.current) {
        return;
      }

      const items = Array.from(
        panelRef.current.querySelectorAll('[role="menuitem"]:not([disabled]):not([aria-disabled="true"])'),
      );
      if (items.length === 0) {
        return;
      }

      const currentIndex = items.indexOf(document.activeElement);
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        items[(currentIndex + 1) % items.length].focus();
      } else if (event.key === 'ArrowUp') {
        event.preventDefault();
        items[(currentIndex - 1 + items.length) % items.length].focus();
      } else if (event.key === 'Home') {
        event.preventDefault();
        items[0].focus();
      } else if (event.key === 'End') {
        event.preventDefault();
        items[items.length - 1].focus();
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, close, role]);

  const toggle = useCallback(() => setOpen((prev) => !prev), []);

  return (
    <div ref={rootRef} className={cn('relative inline-flex', className)}>
      <div ref={triggerWrapRef} className="inline-flex">
        {typeof trigger === 'function'
          ? trigger({
              open,
              toggle,
              close: () => close(true),
              triggerProps: {
                'aria-haspopup': role === 'menu' ? 'menu' : 'dialog',
                'aria-expanded': open,
                'aria-controls': open ? menuId : undefined,
                onClick: toggle,
              },
            })
          : trigger}
      </div>

      {open && (
        <div
          ref={panelRef}
          id={menuId}
          role={role}
          aria-label={label}
          className={cn(
            'absolute top-full z-[var(--z-modal)] mt-1.5 max-w-[calc(100vw-1.5rem)] overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-1 shadow-[var(--shadow-md)]',
            align === 'left' ? 'left-0' : 'right-0',
            widthClass,
            panelClassName,
          )}
        >
          {typeof children === 'function' ? children({ close: () => close(false) }) : children}
        </div>
      )}
    </div>
  );
}

export function DropdownItem({
  icon = null,
  shortcut = '',
  danger = false,
  disabled = false,
  to = null,
  onClick,
  onClose,
  children,
  className,
}) {
  const itemClasses = cn(
    'flex w-full items-center gap-2.5 rounded-[var(--radius-md)] px-2.5 py-2 text-left text-[13px] font-medium transition-colors duration-[var(--duration-fast)]',
    'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
    danger
      ? 'text-[var(--color-error-text)] hover:bg-[var(--color-error-soft)]'
      : 'text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
    disabled && 'pointer-events-none opacity-50',
    className,
  );

  const inner = (
    <>
      {icon && (
        <span
          aria-hidden="true"
          className={cn(
            'inline-flex shrink-0 items-center',
            danger ? 'text-[var(--color-error-text)]' : 'text-[var(--color-text-muted)]',
          )}
        >
          {icon}
        </span>
      )}
      <span className="min-w-0 flex-1 truncate">{children}</span>
      {shortcut && (
        <span className="font-code shrink-0 text-[11px] text-[var(--color-text-muted)]">
          {shortcut}
        </span>
      )}
    </>
  );

  if (to && !disabled) {
    return (
      <Link
        role="menuitem"
        to={to}
        onClick={() => {
          onClick?.();
          onClose?.();
        }}
        className={itemClasses}
      >
        {inner}
      </Link>
    );
  }

  return (
    <button
      type="button"
      role="menuitem"
      disabled={disabled}
      onClick={() => {
        onClick?.();
        onClose?.();
      }}
      className={itemClasses}
    >
      {inner}
    </button>
  );
}

export function DropdownLabel({ children, className }) {
  return (
    <div
      className={cn(
        'px-2.5 py-1.5 text-[11px] font-semibold text-[var(--color-text-muted)]',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function DropdownSeparator({ className }) {
  return (
    <div
      role="separator"
      className={cn('my-1 h-px w-full bg-[var(--color-border)]', className)}
    />
  );
}

export default Dropdown;
