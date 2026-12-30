import { Clock, Cpu, Sparkles } from 'lucide-react';

/**
 * Compact verified telemetry strip displaying model, prompt version, latency, and token usage.
 */
export default function AIResultActions({ result, actions = null }) {
  if (!result) return null;

  const totalTokens = result?.usage_metadata?.total_tokens;

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border)] pt-3">
      <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--color-text-muted)]">
        {result.model && (
          <span className="inline-flex items-center gap-1">
            <Cpu className="h-3 w-3" aria-hidden="true" />
            <span>{result.model}</span>
          </span>
        )}
        {result.prompt_version && (
          <span className="inline-flex items-center gap-1">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            <span>v{result.prompt_version}</span>
          </span>
        )}
        {typeof result.duration_ms === 'number' && (
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Clock className="h-3 w-3" aria-hidden="true" />
            <span>{result.duration_ms} ms</span>
          </span>
        )}
        {typeof totalTokens === 'number' && (
          <span className="tabular-nums">{totalTokens.toLocaleString()} tokens</span>
        )}
      </div>

      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
