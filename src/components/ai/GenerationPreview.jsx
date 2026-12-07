import { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Copy,
  FilePlus2,
  RefreshCw,
  Replace,
  Sparkles,
  X,
} from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import { PERSONALIZATION_FIELD_META } from '@/constants/emailGenerationCategories';
import GenerationVariationList from '@/components/ai/GenerationVariationList';

/**
 * Preview panel for generated email body content before any editor insertion.
 * Clearly shows personalization used, missing information warnings, and explicit actions.
 */
export default function GenerationPreview({
  result,
  variations = [],
  selectedIndex = 0,
  onSelectVariation,
  mode = 'standalone',
  hasExistingBody = false,
  isGenerating = false,
  onInsertAtCursor,
  onRequestReplace,
  onOpenInCompose,
  onRegenerate,
  onGenerateAlternative,
  onCancel,
}) {
  const [copied, setCopied] = useState(false);

  const variation = variations[selectedIndex] || variations[0];
  if (!variation) return null;

  const handleCopy = async () => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(variation.body_text);
      }
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  const usedPersonalization = Array.isArray(variation.used_personalization)
    ? variation.used_personalization
    : [];
  const missingInfo = Array.isArray(variation.missing_information)
    ? variation.missing_information
    : [];

  return (
    <div
      data-testid="generation-preview"
      className="space-y-4 rounded-xl border border-neutral-200 bg-white p-4 shadow-xs sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-100 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-neutral-900">
            <Sparkles className="h-4 w-4 text-primary-600" />
            Generated Email Preview
          </span>
          {result?.category_label && <Badge variant="neutral">{result.category_label}</Badge>}
          {result?.communication_style && (
            <Badge variant="info">{result.communication_style}</Badge>
          )}
          {result?.idempotent_replay && <Badge variant="neutral">Cached replay</Badge>}
        </div>

        <div className="flex items-center gap-2 text-[11px] text-neutral-500">
          {result?.model && <span>Model: {result.model}</span>}
          {result?.duration_ms != null && <span>• {result.duration_ms} ms</span>}
          {result?.usage?.total_tokens != null && (
            <span>• {result.usage.total_tokens} tokens</span>
          )}
        </div>
      </div>

      <GenerationVariationList
        variations={variations}
        selectedIndex={selectedIndex}
        onSelect={onSelectVariation}
      />

      <div className="rounded-lg border border-neutral-200 bg-neutral-50/70 p-4">
        <div className="mb-2 flex items-center justify-between text-xs text-neutral-500">
          <span className="font-medium text-neutral-700">
            {variation.label || 'Email body draft'} (body only — your subject line is unchanged)
          </span>
          <span>
            {variation.word_count} words • {variation.char_count} chars
          </span>
        </div>

        <div
          data-testid="generated-body-text"
          className="whitespace-pre-wrap rounded-md border border-neutral-200 bg-white p-4 text-sm leading-relaxed text-neutral-900"
        >
          {variation.body_text}
        </div>

        {variation.generation_notes && (
          <p className="mt-2.5 text-xs text-neutral-600">
            <span className="font-semibold text-neutral-800">Notes:</span>{' '}
            {variation.generation_notes}
          </p>
        )}
      </div>

      {usedPersonalization.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="font-medium text-neutral-600">Personalization applied:</span>
          {usedPersonalization.map((key) => (
            <Badge key={key} variant="success">
              {PERSONALIZATION_FIELD_META[key] || key}
            </Badge>
          ))}
        </div>
      )}

      {missingInfo.length > 0 && (
        <div
          role="alert"
          className="rounded-lg border border-amber-200 bg-amber-50/80 p-3 text-xs text-amber-900"
        >
          <p className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
            Details you may want to add before sending
          </p>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-amber-800">
            {missingInfo.map((item, idx) => (
              <li key={`${idx}-${item}`}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-neutral-100 pt-3">
        <div className="flex flex-wrap items-center gap-2">
          {mode === 'compose' ? (
            <>
              <Button
                type="button"
                variant="primary"
                size="sm"
                leftIcon={<Replace className="h-3.5 w-3.5" />}
                disabled={isGenerating}
                onClick={() => onRequestReplace?.(variation)}
              >
                {hasExistingBody ? 'Replace content' : 'Insert into editor'}
              </Button>
              {hasExistingBody && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  leftIcon={<FilePlus2 className="h-3.5 w-3.5" />}
                  disabled={isGenerating}
                  onClick={() => onInsertAtCursor?.(variation)}
                >
                  Insert at cursor
                </Button>
              )}
            </>
          ) : (
            <Button
              type="button"
              variant="primary"
              size="sm"
              rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
              disabled={isGenerating}
              onClick={() => onOpenInCompose?.(variation)}
            >
              Open in Compose Email
            </Button>
          )}

          <Button
            type="button"
            variant="secondary"
            size="sm"
            leftIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            onClick={handleCopy}
          >
            {copied ? 'Copied' : 'Copy content'}
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            loading={isGenerating}
            onClick={() => onRegenerate?.()}
          >
            Regenerate
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            leftIcon={<Sparkles className="h-3.5 w-3.5" />}
            disabled={isGenerating}
            onClick={() => onGenerateAlternative?.()}
          >
            Generate alternative
          </Button>
          {onCancel && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              leftIcon={<X className="h-3.5 w-3.5" />}
              disabled={isGenerating}
              onClick={onCancel}
            >
              Cancel
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
