import {
  CheckCheck,
  Maximize2,
  Minimize2,
  RefreshCw,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { WRITING_IMPROVE_ACTIONS, WRITING_TOOLS } from '@/constants/writingTools';
import { cn } from '@/utils/cn';

const TOOL_ICONS = {
  rewrite: RefreshCw,
  grammar: CheckCheck,
  tone: Wand2,
  shorten: Minimize2,
  expand: Maximize2,
  improve: Sparkles,
};

/**
 * Tool switcher for the 6 Phase 11 writing tools + sub-action selector for
 * Writing Improvement (Professionalism, Clarity, Readability, Simplify, Sentence Structure).
 */
export default function WritingActionSelector({
  activeTool = 'rewrite',
  onSelectTool,
  improveAction = 'improve_clarity',
  onSelectImproveAction,
  disabled = false,
  compact = false,
}) {
  return (
    <div className="space-y-3">
      <div
        role="tablist"
        aria-label="AI writing tools"
        className="flex flex-wrap gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-1"
      >
        {WRITING_TOOLS.map((tool) => {
          const Icon = TOOL_ICONS[tool.id] || Sparkles;
          const active = tool.id === activeTool;
          return (
            <button
              key={tool.id}
              type="button"
              role="tab"
              aria-selected={active}
              disabled={disabled}
              onClick={() => onSelectTool?.(tool.id)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                active
                  ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-xs ring-1 ring-[var(--color-border)]'
                  : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                disabled && 'cursor-not-allowed opacity-60',
              )}
            >
              <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <span>{compact ? tool.shortLabel : tool.label}</span>
            </button>
          );
        })}
      </div>

      {activeTool === 'improve' && (
        <fieldset className="space-y-2" disabled={disabled}>
          <legend className="text-xs font-medium text-[var(--color-text-secondary)]">
            Improvement focus
          </legend>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {WRITING_IMPROVE_ACTIONS.map((item) => {
              const selected = item.id === improveAction;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => onSelectImproveAction?.(item.id)}
                  className={cn(
                    'flex flex-col items-start rounded-[var(--radius-md)] border p-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                    selected
                      ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                  )}
                >
                  <span className="text-xs font-semibold">{item.label}</span>
                  <span className="mt-0.5 text-[11px] leading-snug opacity-80">
                    {item.description}
                  </span>
                </button>
              );
            })}
          </div>
        </fieldset>
      )}
    </div>
  );
}
