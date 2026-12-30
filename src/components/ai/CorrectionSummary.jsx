import { AlertCircle, AlertTriangle, CheckCircle2, Info } from 'lucide-react';
import { Badge } from '@/components/ui';

/**
 * Displays structured grammar corrections, summary of changes made,
 * constraint warnings (e.g. shortening limits), and missing factual details.
 */
export default function CorrectionSummary({
  correctionSummary = '',
  corrections = [],
  changesMade = [],
  warnings = [],
  missingInformation = [],
}) {
  const hasSummary = Boolean(correctionSummary);
  const hasCorrections = Array.isArray(corrections) && corrections.length > 0;
  const hasChanges = Array.isArray(changesMade) && changesMade.length > 0;
  const hasWarnings = Array.isArray(warnings) && warnings.length > 0;
  const hasMissing = Array.isArray(missingInformation) && missingInformation.length > 0;

  if (!hasSummary && !hasCorrections && !hasChanges && !hasWarnings && !hasMissing) {
    return null;
  }

  return (
    <div data-testid="correction-summary" className="space-y-3">
      {(hasSummary || hasChanges) && (
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
          <div className="flex items-start gap-2">
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-success-text)]"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1 space-y-2">
              <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                Summary of improvements
              </p>
              {hasSummary && (
                <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                  {correctionSummary}
                </p>
              )}
              {hasChanges && (
                <ul className="list-disc space-y-1 pl-4 text-xs text-[var(--color-text-secondary)]">
                  {changesMade.map((change, idx) => (
                    <li key={`${idx}-${change.slice(0, 24)}`}>{change}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {hasCorrections && (
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5">
          <p className="mb-2 text-xs font-semibold text-[var(--color-text-primary)]">
            Identified corrections ({corrections.length})
          </p>
          <ul className="space-y-2">
            {corrections.map((item, idx) => (
              <li
                key={`${idx}-${item.original?.slice(0, 20) || 'fix'}`}
                className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="neutral" size="sm" className="capitalize">
                    {(item.category || 'grammar').replace(/_/g, ' ')}
                  </Badge>
                  {item.original && (
                    <span className="line-through text-[var(--color-error-text)]">
                      {item.original}
                    </span>
                  )}
                  {item.original && item.corrected && (
                    <span className="text-[var(--color-text-muted)]" aria-hidden="true">
                      →
                    </span>
                  )}
                  {item.corrected && (
                    <span className="font-medium text-[var(--color-success-text)]">
                      {item.corrected}
                    </span>
                  )}
                </div>
                {item.reason && (
                  <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">{item.reason}</p>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {hasWarnings && (
        <div
          role="note"
          className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            <div className="space-y-1">
              <p className="font-semibold">Important notes</p>
              <ul className="list-disc space-y-0.5 pl-4">
                {warnings.map((warning, idx) => (
                  <li key={`${idx}-${warning.slice(0, 24)}`}>{warning}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {hasMissing && (
        <div
          role="note"
          className="rounded-[var(--radius-md)] border border-[var(--color-info-border)] bg-[var(--color-info-soft)] p-3 text-xs text-[var(--color-info-text)]"
        >
          <div className="flex items-start gap-2">
            {hasWarnings ? (
              <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            )}
            <div className="space-y-1">
              <p className="font-semibold">Details you may want to add</p>
              <p className="opacity-85">
                Gemini did not invent these missing details — review and fill them in if needed:
              </p>
              <ul className="list-disc space-y-0.5 pl-4">
                {missingInformation.map((info, idx) => (
                  <li key={`${idx}-${info.slice(0, 24)}`}>{info}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
