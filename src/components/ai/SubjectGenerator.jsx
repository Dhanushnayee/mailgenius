import { useMemo, useState } from 'react';
import { Type } from 'lucide-react';
import { Button, Dialog, Input } from '@/components/ui';
import AIContentInput from '@/components/ai/AIContentInput';
import AIContentPreview from '@/components/ai/AIContentPreview';
import AIProcessingState from '@/components/ai/AIProcessingState';
import AIErrorState from '@/components/ai/AIErrorState';
import SubjectSuggestions from '@/components/ai/SubjectSuggestions';
import { useSubjectGeneration } from '@/hooks/useSubjectGeneration';
import {
  PHASE12_MAX_INSTRUCTIONS_CHARS,
  PHASE12_MAX_PURPOSE_CHARS,
  PHASE12_MIN_EMAIL_CHARS,
  SUBJECT_CATEGORIES,
} from '@/constants/phase12Tools';
import { cn } from '@/utils/cn';

/**
 * Complete AI Subject Generator workspace for standalone page and Compose Email modal.
 * Generates 3–5 honest subject suggestions from email body alone (with optional purpose/category/context).
 * Strictly never modifies the email body or overwrites an existing subject without confirmation.
 */
export default function SubjectGenerator({
  mode = 'standalone',
  initialEmailBody = '',
  existingSubject = '',
  draftId = null,
  composeRevision = 0,
  onApplySubject = null,
}) {
  const [emailBody, setEmailBody] = useState(initialEmailBody);
  const [emailPurpose, setEmailPurpose] = useState('');
  const [category, setCategory] = useState('professional');
  const [suggestionCount, setSuggestionCount] = useState(4);
  const [recipientName, setRecipientName] = useState('');
  const [recipientRole, setRecipientRole] = useState('');
  const [additionalInstructions, setAdditionalInstructions] = useState('');
  const [validationError, setValidationError] = useState('');
  const [requestRevision, setRequestRevision] = useState(composeRevision);
  const [pendingSubject, setPendingSubject] = useState(null);

  const { loading, result, error, generateSubjects, cancel, reset } = useSubjectGeneration();

  const buildPayload = (alternativeAngle = '') => {
    const next = {
      email_body: emailBody.trim(),
      category,
      suggestion_count: suggestionCount,
    };
    if (emailPurpose.trim()) next.email_purpose = emailPurpose.trim();
    if (recipientName.trim()) next.recipient_name = recipientName.trim();
    if (recipientRole.trim()) next.recipient_role = recipientRole.trim();
    if (additionalInstructions.trim()) next.additional_instructions = additionalInstructions.trim();
    if (alternativeAngle) next.alternative_angle = alternativeAngle;
    if (draftId) next.draft_id = draftId;
    return next;
  };

  const payloadPreview = useMemo(
    () => buildPayload(),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [emailBody, emailPurpose, category, suggestionCount, recipientName, recipientRole, additionalInstructions, draftId],
  );

  const runGeneration = async (alternativeAngle = '') => {
    if (emailBody.trim().length < PHASE12_MIN_EMAIL_CHARS) {
      setValidationError(
        `Please enter at least ${PHASE12_MIN_EMAIL_CHARS} characters of email body content.`,
      );
      return;
    }
    setValidationError('');
    setRequestRevision(composeRevision);
    await generateSubjects(buildPayload(alternativeAngle));
  };

  const hasExistingSubject = Boolean(existingSubject && existingSubject.trim());
  const staleWarning = mode === 'compose' && Boolean(result) && composeRevision !== requestRevision;

  const handleSelectSubject = (suggestion) => {
    if (mode === 'compose' && staleWarning) return;
    if (mode === 'compose' && hasExistingSubject) {
      setPendingSubject(suggestion);
      return;
    }
    onApplySubject?.(suggestion);
  };

  return (
    <div className="space-y-5">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          runGeneration('');
        }}
        className="space-y-5"
      >
        <AIContentInput
          id="subject-generator-body"
          label="Email body"
          description="You can generate relevant subjects using only the email body. Your body text is never modified."
          value={emailBody}
          onChange={(val) => {
            setEmailBody(val);
            if (validationError) setValidationError('');
          }}
          placeholder="Paste or write your email body..."
          rows={6}
          disabled={loading}
          error={validationError}
          onClear={() => {
            setEmailBody('');
            setValidationError('');
            reset();
          }}
        />

        {/* Communication category */}
        <div className="space-y-2">
          <span className="text-xs font-semibold text-[var(--color-text-primary)]">
            Communication category
          </span>
          <div
            role="radiogroup"
            aria-label="Subject category"
            className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5"
          >
            {SUBJECT_CATEGORIES.map((item) => {
              const selected = item.id === category;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  disabled={loading}
                  onClick={() => setCategory(item.id)}
                  className={cn(
                    'rounded-[var(--radius-md)] border px-2.5 py-2 text-center text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-soft)]',
                    selected
                      ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                  )}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Suggestion count 3–5 + optional purpose/recipient */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Input
            id="subject-email-purpose"
            label="Email purpose (optional)"
            maxLength={PHASE12_MAX_PURPOSE_CHARS}
            placeholder="e.g. Share Q3 project timeline"
            value={emailPurpose}
            onChange={(e) => setEmailPurpose(e.target.value)}
            disabled={loading}
          />
          <Input
            id="subject-recipient-name"
            label="Recipient name (optional)"
            placeholder="e.g. Priya Sharma"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
            disabled={loading}
          />
          <Input
            id="subject-recipient-role"
            label="Recipient role (optional)"
            placeholder="e.g. Hiring Manager"
            value={recipientRole}
            onChange={(e) => setRecipientRole(e.target.value)}
            disabled={loading}
          />
        </div>

        <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_auto]">
          <Input
            id="subject-instructions"
            label="Additional instructions (optional)"
            maxLength={PHASE12_MAX_INSTRUCTIONS_CHARS}
            placeholder="e.g. Keep under 50 characters, mention invoice reference..."
            value={additionalInstructions}
            onChange={(e) => setAdditionalInstructions(e.target.value)}
            disabled={loading}
          />

          <div className="space-y-1.5">
            <span className="block text-xs font-medium text-[var(--color-text-primary)]">
              Suggestions (3–5)
            </span>
            <div className="inline-flex items-center gap-1" role="group" aria-label="Number of subject suggestions">
              {[3, 4, 5].map((count) => (
                <button
                  key={count}
                  type="button"
                  aria-pressed={suggestionCount === count}
                  disabled={loading}
                  onClick={() => setSuggestionCount(count)}
                  className={cn(
                    'h-10 w-10 rounded-[var(--radius-md)] border text-xs font-semibold transition-colors',
                    suggestionCount === count
                      ? 'border-[var(--color-primary)] bg-[var(--color-primary)] text-white'
                      : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                  )}
                >
                  {count}
                </button>
              ))}
            </div>
          </div>
        </div>

        <AIContentPreview
          payload={payloadPreview}
          summaryLabel="Only your email body and optional fields above are sent to Gemini."
        />

        <div className="flex flex-wrap items-center justify-end gap-2">
          <Button
            type="submit"
            loading={loading}
            disabled={loading}
            leftIcon={<Type className="h-4 w-4" aria-hidden="true" />}
          >
            Generate Subjects
          </Button>
        </div>
      </form>

      {loading && (
        <AIProcessingState
          title="Generating subject suggestions..."
          description="Creating 3–5 concise, content-grounded subject lines without clickbait or invented urgency."
          onCancel={cancel}
        />
      )}

      <AIErrorState error={error} onRetry={() => runGeneration('')} />

      {!loading && result && (
        <SubjectSuggestions
          result={result}
          mode={mode}
          hasExistingSubject={hasExistingSubject}
          staleWarning={staleWarning}
          loading={loading}
          onSelectSubject={handleSelectSubject}
          onRegenerate={() => runGeneration('')}
          onGenerateMore={() =>
            runGeneration('Provide fresh, distinct subject line angles covering the exact same email content.')
          }
        />
      )}

      <Dialog
        open={Boolean(pendingSubject)}
        onClose={() => setPendingSubject(null)}
        onConfirm={() => {
          if (pendingSubject) {
            onApplySubject?.(pendingSubject);
          }
          setPendingSubject(null);
        }}
        title="Replace existing subject line?"
        description={`Replace your current subject ("${existingSubject}") with "${pendingSubject?.text || ''}"? Your email body, recipients, draft ID, and attachments will not be modified.`}
        confirmLabel="Replace subject"
        cancelLabel="Cancel"
      />
    </div>
  );
}
