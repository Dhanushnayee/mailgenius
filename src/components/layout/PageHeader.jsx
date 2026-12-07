import { cn } from '@/utils/cn';
import Breadcrumbs from '@/components/ui/Breadcrumbs';

/**
 * Consistent page-level header featuring optional breadcrumbs, single h1 title,
 * concise subtitle, and responsive right-aligned action cluster.
 */
export default function PageHeader({
  title,
  description = '',
  breadcrumbs = null,
  actions = null,
  meta = null,
  className,
}) {
  return (
    <header
      className={cn(
        'mb-6 flex flex-col gap-4 border-b border-[var(--color-border)] pb-5 sm:flex-row sm:items-end sm:justify-between',
        className,
      )}
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        {breadcrumbs && breadcrumbs.length > 0 && <Breadcrumbs items={breadcrumbs} className="mb-1" />}
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-page-title text-[var(--color-text-primary)]">{title}</h1>
          {meta}
        </div>
        {description && (
          <p className="max-w-2xl text-sm leading-relaxed text-[var(--color-text-secondary)]">
            {description}
          </p>
        )}
      </div>

      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2.5">{actions}</div>
      )}
    </header>
  );
}
