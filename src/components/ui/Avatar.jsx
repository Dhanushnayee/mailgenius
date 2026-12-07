import { useState } from 'react';
import { cn } from '@/utils/cn';

const SIZE_CLASSES = {
  xs: 'h-6 w-6 text-[10px]',
  sm: 'h-7 w-7 text-[11px]',
  md: 'h-8 w-8 text-xs',
  lg: 'h-10 w-10 text-sm',
  xl: 'h-12 w-12 text-base',
  '2xl': 'h-20 w-20 text-2xl',
};

function deriveInitials(name, fallback) {
  if (fallback) {
    return fallback.slice(0, 2).toUpperCase();
  }
  if (!name || typeof name !== 'string') {
    return 'MG';
  }
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

/**
 * Accessible Avatar displaying either an image with automatic fallback or neutral initials.
 * Tracks the failed src URL so updating to a newly uploaded avatar clears prior load errors.
 */
export default function Avatar({ src = '', alt = '', name = '', initials = '', size = 'md', className }) {
  const [failedSrc, setFailedSrc] = useState('');
  const label = deriveInitials(name, initials);
  const showImage = Boolean(src) && failedSrc !== src;

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] font-display font-semibold text-[var(--color-text-secondary)] select-none',
        SIZE_CLASSES[size] || SIZE_CLASSES.md,
        className,
      )}
      aria-label={alt || name || undefined}
    >
      {showImage ? (
        <img
          key={src}
          src={src}
          alt={alt || name}
          referrerPolicy="no-referrer"
          onError={() => setFailedSrc(src)}
          className="h-full w-full object-cover"
        />
      ) : (
        <span aria-hidden="true">{label}</span>
      )}
    </span>
  );
}
