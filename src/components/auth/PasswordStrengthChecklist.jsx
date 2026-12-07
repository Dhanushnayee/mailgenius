import { Check } from 'lucide-react';
import { getPasswordRequirements } from '@/utils/authValidation';
import { cn } from '@/utils/cn';

/**
 * Compact password requirement feedback synchronized with backend validators.
 */
export default function PasswordStrengthChecklist({ password = '' }) {
  const requirements = getPasswordRequirements(password);
  const hasValue = password.length > 0;

  return (
    <ul
      aria-label="Password requirements"
      className="grid grid-cols-1 gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2.5 text-xs sm:grid-cols-2"
    >
      {requirements.map((item) => (
        <li
          key={item.id}
          className={cn(
            'flex items-center gap-1.5 transition-colors duration-[var(--duration-fast)]',
            item.met
              ? 'font-medium text-[var(--color-success-text)]'
              : hasValue
                ? 'text-[var(--color-text-secondary)]'
                : 'text-[var(--color-text-muted)]',
          )}
        >
          <span
            aria-hidden="true"
            className={cn(
              'inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full border',
              item.met
                ? 'border-[var(--color-success)] bg-[var(--color-success)] text-white'
                : 'border-[var(--color-border-strong)] bg-[var(--color-surface)]',
            )}
          >
            {item.met && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
          </span>
          <span>{item.label}</span>
        </li>
      ))}
    </ul>
  );
}
