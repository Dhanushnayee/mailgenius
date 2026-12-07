import { useMemo, useState } from 'react';
import { ListChecks } from 'lucide-react';
import { Button } from '@/components/ui';
import AIContentInput from '@/components/ai/AIContentInput';
import AIContentPreview from '@/components/ai/AIContentPreview';
import AIProcessingState from '@/components/ai/AIProcessingState';
import AIErrorState from '@/components/ai/AIErrorState';
import SummaryOptions from '@/components/ai/SummaryOptions';
import SummaryResult from '@/components/ai/SummaryResult';
import { useEmailSummary } from '@/hooks/useEmailSummary';
import {
  PHASE12_MAX_CONTEXT_CHARS,
  PHASE12_MIN_EMAIL_CHARS,
} from '@/constants/phase12Tools';

/**
 * Complete Email Summarizer workspace for standalone page and Compose Email modal.
 */
export default function EmailSummarizer({
  mode = 'standalone',
  initialEmailContent = '',
  draftId = null,
  onOpenInCompose = null,
}) {
  const [emailContent, setEmailContent] = useState(initialEmailContent);
  const [conversationContext, setConversationContext] = useState('');
  const [summaryFormat, setSummaryFormat] = useState('short');
  const [summaryLength, setSummaryLength] = useState('short');
  const [validationError, setValidationError] = useState('');

  const { loading, result, error, summarize, cancel, reset } = useEmailSummary();

  const payload = useMemo(() => {
    const next = {
      email_content: emailContent.trim(),
      summary_format: summaryFormat,
      summary_length: summaryLength,
    };
    if (conversationContext.trim()) {
      next.conversation_context = conversationContext.trim();
    }
    if (draftId) {
      next.draft_id = draftId;
    }
    return next;
  }, [emailContent, conversationContext, summaryFormat, summaryLength, draftId]);

  const runSummarize = async () => {
    if (emailContent.trim().length < PHASE12_MIN_EMAIL_CHARS) {
      setValidationError(
        `Please enter at least ${PHASE12_MIN_EMAIL_CHARS} characters of email content to summarize.`,
      );
      return;
    }
    setValidationError('');
    await summarize(payload);
  };

  return (
    <div className="space-y-5">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          runSummarize();
        }}
        className="space-y-5"
      >
        <AIContentInput
          id="summarizer-email-input"
          label="Email content to summarize"
          description="Paste any long email or message content. Only explicitly stated facts and action items will be extracted."
          value={emailContent}
          onChange={(val) => {
            setEmailContent(val);
            if (validationError) setValidationError('');
          }}
          placeholder="Paste the email content you want summarized..."
          rows={7}
          disabled={loading}
          error={validationError}
          onClear={() => {
            setEmailContent('');
            setConversationContext('');
            setValidationError('');
            reset();
          }}
        />

        <div className="space-y-1.5">
          <label
            htmlFor="summarizer-context"
            className="text-xs font-medium text-[var(--color-text-primary)]"
          >
            Conversation context (optional)
          </label>
          <textarea
            id="summarizer-context"
            rows={2}
            maxLength={PHASE12_MAX_CONTEXT_CHARS}
            value={conversationContext}
            onChange={(event) => setConversationContext(event.target.value)}
            disabled={loading}
            placeholder="Optional context (e.g. Q3 vendor renewal discussion)..."
            className="w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
          />
        </div>

        <SummaryOptions
          summaryFormat={summaryFormat}
          onFormatChange={setSummaryFormat}
          summaryLength={summaryLength}
          onLengthChange={setSummaryLength}
          disabled={loading}
        />

        <AIContentPreview
          payload={payload}
          summaryLabel="Only the email text and summary options you choose are sent to Gemini."
        />

        <div className="flex flex-wrap items-center justify-end gap-2">
          <Button
            type="submit"
            loading={loading}
            disabled={loading}
            leftIcon={<ListChecks className="h-4 w-4" aria-hidden="true" />}
          >
            Summarize Email
          </Button>
        </div>
      </form>

      {loading && (
        <AIProcessingState
          title="Summarizing email..."
          description="Extracting key points, dates, decisions, and explicit action items with Gemini."
          onCancel={cancel}
        />
      )}

      <AIErrorState error={error} onRetry={runSummarize} />

      {!loading && result && (
        <SummaryResult
          result={result}
          mode={mode}
          loading={loading}
          onRegenerate={runSummarize}
          onOpenInCompose={onOpenInCompose}
        />
      )}
    </div>
  );
}
