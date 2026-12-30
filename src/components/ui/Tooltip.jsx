import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { cn } from '@/utils/cn';

/**
 * Portal-rendered accessible Tooltip that avoids clipping inside scrollable
 * containers such as the collapsed desktop sidebar.
 */
export default function Tooltip({
  content = '',
  side = 'top',
  disabled = false,
  delay = 140,
  children,
  className,
}) {
  const [visible, setVisible] = useState(false);
  const [coords, setCoords] = useState({ top: 0, left: 0 });
  const triggerRef = useRef(null);
  const timerRef = useRef(null);
  const tooltipId = useId();

  const updatePosition = useCallback(() => {
    const el = triggerRef.current;
    if (!el) {
      return;
    }
    const rect = el.getBoundingClientRect();
    const gap = 8;

    if (side === 'right') {
      setCoords({
        top: rect.top + rect.height / 2,
        left: rect.right + gap,
      });
    } else if (side === 'bottom') {
      setCoords({
        top: rect.bottom + gap,
        left: rect.left + rect.width / 2,
      });
    } else {
      setCoords({
        top: rect.top - gap,
        left: rect.left + rect.width / 2,
      });
    }
  }, [side]);

  const show = useCallback(() => {
    if (disabled || !content) {
      return;
    }
    window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => {
      updatePosition();
      setVisible(true);
    }, delay);
  }, [disabled, content, delay, updatePosition]);

  const hide = useCallback(() => {
    window.clearTimeout(timerRef.current);
    setVisible(false);
  }, []);

  useEffect(() => {
    if (disabled) {
      hide();
    }
    return () => window.clearTimeout(timerRef.current);
  }, [disabled, hide]);

  const transformClass =
    side === 'right'
      ? '-translate-y-1/2'
      : side === 'bottom'
        ? '-translate-x-1/2'
        : '-translate-x-1/2 -translate-y-full';

  return (
    <span
      ref={triggerRef}
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          hide();
        }
      }}
      aria-describedby={visible ? tooltipId : undefined}
      className={cn('inline-flex', className)}
    >
      {children}
      {visible &&
        !disabled &&
        content &&
        typeof document !== 'undefined' &&
        createPortal(
          <span
            id={tooltipId}
            role="tooltip"
            style={{ top: `${coords.top}px`, left: `${coords.left}px` }}
            className={cn(
              'pointer-events-none fixed z-[var(--z-tooltip)] rounded-[var(--radius-sm)] border border-[var(--color-border-strong)] bg-[var(--color-text-primary)] px-2.5 py-1 text-xs font-medium whitespace-nowrap text-[var(--color-surface)] shadow-[var(--shadow-md)]',
              transformClass,
            )}
          >
            {content}
          </span>,
          document.body,
        )}
    </span>
  );
}
