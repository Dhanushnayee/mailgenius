import { ArrowLeftRight } from 'lucide-react';
import { Button, Checkbox } from '@/components/ui';
import { TRANSLATION_LANGUAGES, TRANSLATION_MODES } from '@/constants/phase12Tools';
import { cn } from '@/utils/cn';

/**
 * Source/target language selectors with Auto-detect, Swap button, 5 translation modes,
 * and fact/format preservation checkboxes.
 */
export default function LanguageSelector({
  sourceLanguage,
  onSourceLanguageChange,
  targetLanguage,
  onTargetLanguageChange,
  onSwapLanguages,
  translationMode,
  onModeChange,
  preserveFormatting,
  onPreserveFormattingChange,
  preserveNamesAndTerms,
  onPreserveNamesAndTermsChange,
  preserveLinksAndNumbers,
  onPreserveLinksAndNumbersChange,
  disabled = false,
}) {
  const canSwap = sourceLanguage !== 'auto' && sourceLanguage !== targetLanguage;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_auto_1fr]">
        <div className="space-y-1.5">
          <label
            htmlFor="translator-source-language"
            className="text-xs font-semibold text-[var(--color-text-primary)]"
          >
            Source language
          </label>
          <select
            id="translator-source-language"
            value={sourceLanguage}
            onChange={(event) => onSourceLanguageChange(event.target.value)}
            disabled={disabled}
            className="h-10 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          >
            <option value="auto">Auto-detect language</option>
            {TRANSLATION_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name} ({lang.nativeName})
              </option>
            ))}
          </select>
        </div>

        <div className="flex justify-center">
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-label="Swap languages"
            title={
              canSwap
                ? 'Swap source and target languages'
                : 'Select a specific source language to swap'
            }
            disabled={disabled || !canSwap}
            onClick={onSwapLanguages}
            leftIcon={<ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Swap
          </Button>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="translator-target-language"
            className="text-xs font-semibold text-[var(--color-text-primary)]"
          >
            Target language
          </label>
          <select
            id="translator-target-language"
            value={targetLanguage}
            onChange={(event) => onTargetLanguageChange(event.target.value)}
            disabled={disabled}
            className="h-10 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          >
            {TRANSLATION_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name} ({lang.nativeName})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* 5 translation modes */}
      <div className="space-y-2">
        <span className="text-xs font-semibold text-[var(--color-text-primary)]">
          Translation mode
        </span>
        <div
          role="radiogroup"
          aria-label="Translation mode"
          className="grid grid-cols-1 gap-2 sm:grid-cols-3 lg:grid-cols-5"
        >
          {TRANSLATION_MODES.map((mode) => {
            const selected = mode.id === translationMode;
            return (
              <button
                key={mode.id}
                type="button"
                role="radio"
                aria-checked={selected}
                disabled={disabled}
                onClick={() => onModeChange(mode.id)}
                className={cn(
                  'rounded-[var(--radius-md)] border px-3 py-2 text-left transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-soft)]',
                  selected
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                <div className="text-xs font-semibold">{mode.label}</div>
                <div className="mt-0.5 text-[11px] opacity-80">{mode.hint}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Preservation preferences */}
      <div className="flex flex-wrap gap-4 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5">
        <Checkbox
          id="tr-preserve-formatting"
          label="Preserve paragraphs & lists"
          checked={preserveFormatting}
          onChange={(e) => onPreserveFormattingChange(e.target.checked)}
          disabled={disabled}
        />
        <Checkbox
          id="tr-preserve-names"
          label="Preserve names & technical terms"
          checked={preserveNamesAndTerms}
          onChange={(e) => onPreserveNamesAndTermsChange(e.target.checked)}
          disabled={disabled}
        />
        <Checkbox
          id="tr-preserve-links"
          label="Preserve dates, numbers, URLs & emails"
          checked={preserveLinksAndNumbers}
          onChange={(e) => onPreserveLinksAndNumbersChange(e.target.checked)}
          disabled={disabled}
        />
      </div>
    </div>
  );
}
