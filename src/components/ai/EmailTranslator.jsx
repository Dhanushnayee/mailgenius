import { useMemo, useState } from 'react';
import { Languages } from 'lucide-react';
import { Button, Dialog } from '@/components/ui';
import AIContentInput from '@/components/ai/AIContentInput';
import AIContentPreview from '@/components/ai/AIContentPreview';
import AIProcessingState from '@/components/ai/AIProcessingState';
import AIErrorState from '@/components/ai/AIErrorState';
import LanguageSelector from '@/components/ai/LanguageSelector';
import TranslationComparison from '@/components/ai/TranslationComparison';
import { useEmailTranslation } from '@/hooks/useEmailTranslation';
import {
  PHASE12_MAX_INSTRUCTIONS_CHARS,
  PHASE12_MIN_EMAIL_CHARS,
} from '@/constants/phase12Tools';

/**
 * Complete Email Translator workspace supporting auto-detect, 20 languages, swap,
 * 5 translation modes, preservation controls, and confirmation-gated Compose replacement.
 */
export default function EmailTranslator({
  mode = 'standalone',
  initialEmailContent = '',
  draftId = null,
  hasExistingBody = false,
  editorRevision = 0,
  onInsertTranslation = null,
  onReplaceTranslation = null,
}) {
  const [emailContent, setEmailContent] = useState(initialEmailContent);
  const [sourceLanguage, setSourceLanguage] = useState('auto');
  const [targetLanguage, setTargetLanguage] = useState('te');
  const [translationMode, setTranslationMode] = useState('natural');
  const [preserveFormatting, setPreserveFormatting] = useState(true);
  const [preserveNamesAndTerms, setPreserveNamesAndTerms] = useState(true);
  const [preserveLinksAndNumbers, setPreserveLinksAndNumbers] = useState(true);
  const [additionalInstructions, setAdditionalInstructions] = useState('');
  const [validationError, setValidationError] = useState('');
  const [requestRevision, setRequestRevision] = useState(editorRevision);
  const [pendingReplaceResult, setPendingReplaceResult] = useState(null);

  const { loading, result, error, translate, cancel, reset } = useEmailTranslation();

  const payload = useMemo(() => {
    const next = {
      email_content: emailContent.trim(),
      source_language: sourceLanguage,
      target_language: targetLanguage,
      translation_mode: translationMode,
      preserve_formatting: preserveFormatting,
      preserve_names_and_terms: preserveNamesAndTerms,
      preserve_links_and_numbers: preserveLinksAndNumbers,
    };
    if (additionalInstructions.trim()) {
      next.additional_instructions = additionalInstructions.trim();
    }
    if (draftId) {
      next.draft_id = draftId;
    }
    return next;
  }, [
    emailContent,
    sourceLanguage,
    targetLanguage,
    translationMode,
    preserveFormatting,
    preserveNamesAndTerms,
    preserveLinksAndNumbers,
    additionalInstructions,
    draftId,
  ]);

  const handleSwapLanguages = () => {
    if (sourceLanguage === 'auto' || sourceLanguage === targetLanguage) return;
    const prevSource = sourceLanguage;
    setSourceLanguage(targetLanguage);
    setTargetLanguage(prevSource);
  };

  const runTranslation = async () => {
    if (emailContent.trim().length < PHASE12_MIN_EMAIL_CHARS) {
      setValidationError(
        `Please enter at least ${PHASE12_MIN_EMAIL_CHARS} characters of email content to translate.`,
      );
      return;
    }
    if (sourceLanguage !== 'auto' && sourceLanguage === targetLanguage) {
      setValidationError('Source language and target language must be different.');
      return;
    }
    setValidationError('');
    setRequestRevision(editorRevision);
    await translate(payload);
  };

  const staleWarning = mode === 'compose' && Boolean(result) && editorRevision !== requestRevision;

  const handleRequestReplace = (trResult) => {
    if (staleWarning) return;
    if (hasExistingBody) {
      setPendingReplaceResult(trResult);
    } else {
      onReplaceTranslation?.(trResult);
    }
  };

  return (
    <div className="space-y-5">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          runTranslation();
        }}
        className="space-y-5"
      >
        <LanguageSelector
          sourceLanguage={sourceLanguage}
          onSourceLanguageChange={(val) => {
            setSourceLanguage(val);
            if (validationError) setValidationError('');
          }}
          targetLanguage={targetLanguage}
          onTargetLanguageChange={(val) => {
            setTargetLanguage(val);
            if (validationError) setValidationError('');
          }}
          onSwapLanguages={handleSwapLanguages}
          translationMode={translationMode}
          onModeChange={setTranslationMode}
          preserveFormatting={preserveFormatting}
          onPreserveFormattingChange={setPreserveFormatting}
          preserveNamesAndTerms={preserveNamesAndTerms}
          onPreserveNamesAndTermsChange={setPreserveNamesAndTerms}
          preserveLinksAndNumbers={preserveLinksAndNumbers}
          onPreserveLinksAndNumbersChange={setPreserveLinksAndNumbers}
          disabled={loading}
        />

        <AIContentInput
          id="translator-source-input"
          label="Source email content"
          description="Original text is never overwritten automatically. Review the side-by-side translation first."
          value={emailContent}
          onChange={(val) => {
            setEmailContent(val);
            if (validationError) setValidationError('');
          }}
          placeholder="Paste or type the email you want to translate..."
          rows={6}
          disabled={loading}
          error={validationError}
          onClear={() => {
            setEmailContent('');
            setValidationError('');
            reset();
          }}
        />

        <div className="space-y-1.5">
          <label
            htmlFor="translator-instructions"
            className="text-xs font-medium text-[var(--color-text-primary)]"
          >
            Additional translation instructions (optional)
          </label>
          <input
            id="translator-instructions"
            type="text"
            maxLength={PHASE12_MAX_INSTRUCTIONS_CHARS}
            value={additionalInstructions}
            onChange={(event) => setAdditionalInstructions(event.target.value)}
            disabled={loading}
            placeholder="e.g. Keep product name 'MailGenius AI' in English, use polite plural address..."
            className="h-10 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
          />
        </div>

        <AIContentPreview
          payload={payload}
          summaryLabel="Only your source email and selected translation settings are sent to Gemini."
        />

        <div className="flex flex-wrap items-center justify-end gap-2">
          <Button
            type="submit"
            loading={loading}
            disabled={loading}
            leftIcon={<Languages className="h-4 w-4" aria-hidden="true" />}
          >
            Translate Email
          </Button>
        </div>
      </form>

      {loading && (
        <AIProcessingState
          title="Translating email..."
          description="Translating accurately while preserving names, dates, numbers, URLs, and formatting."
          onCancel={cancel}
        />
      )}

      <AIErrorState error={error} onRetry={runTranslation} />

      {!loading && result && (
        <TranslationComparison
          result={result}
          mode={mode}
          staleWarning={staleWarning}
          loading={loading}
          onRegenerate={runTranslation}
          onInsertTranslation={(res) => onInsertTranslation?.(res)}
          onReplaceTranslation={mode === 'compose' ? handleRequestReplace : null}
        />
      )}

      <Dialog
        open={Boolean(pendingReplaceResult)}
        onClose={() => setPendingReplaceResult(null)}
        onConfirm={() => {
          if (pendingReplaceResult) {
            onReplaceTranslation?.(pendingReplaceResult);
          }
          setPendingReplaceResult(null);
        }}
        title="Replace email body with translation?"
        description="Your current Compose Email body will be replaced with the translated content. Your subject line, recipients, draft ID, and attachments remain unchanged."
        confirmLabel="Replace content"
        cancelLabel="Cancel"
      />
    </div>
  );
}
