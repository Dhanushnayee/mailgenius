import { useState } from 'react';
import { ChevronDown, ChevronUp, Sparkles, UserCheck } from 'lucide-react';
import { Button, Checkbox, Input } from '@/components/ui';
import AIContentInput from '@/components/ai/AIContentInput';
import AIContentPreview from '@/components/ai/AIContentPreview';
import SmartReplyOptions from '@/components/ai/SmartReplyOptions';
import {
  PHASE12_MAX_CONTEXT_CHARS,
  PHASE12_MAX_INSTRUCTIONS_CHARS,
} from '@/constants/phase12Tools';

/**
 * Smart Reply input form supporting original-email-only generation plus optional
 * context, instructions, and explicit opt-in sender/recipient personalization.
 */
export default function SmartReplyForm({
  emailContent,
  onEmailContentChange,
  objective,
  onObjectiveChange,
  variationCount,
  onVariationCountChange,
  conversationContext,
  onConversationContextChange,
  additionalInstructions,
  onAdditionalInstructionsChange,
  personalization,
  onPersonalizationChange,
  profileDefaults = {},
  profileOptIn = {},
  onToggleProfileField,
  payloadPreview = {},
  validationError = '',
  loading = false,
  onSubmit,
  onClear,
}) {
  const [showContext, setShowContext] = useState(false);

  const hasProfileOptions = Boolean(
    profileDefaults.fullName || profileDefaults.jobTitle || profileDefaults.company,
  );

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="space-y-5"
    >
      <AIContentInput
        id="smart-reply-source-email"
        label="Original email to reply to"
        description="Paste the incoming email message. You can generate replies using only this email."
        value={emailContent}
        onChange={onEmailContentChange}
        placeholder="Paste the email you received (e.g. meeting invite, client question, project inquiry)..."
        rows={6}
        disabled={loading}
        error={validationError}
        onClear={onClear}
      />

      <SmartReplyOptions
        objective={objective}
        onObjectiveChange={onObjectiveChange}
        variationCount={variationCount}
        onVariationCountChange={onVariationCountChange}
        disabled={loading}
      />

      <div className="space-y-1.5">
        <label
          htmlFor="smart-reply-instructions"
          className="text-xs font-medium text-[var(--color-text-primary)]"
        >
          Additional instructions {objective === 'custom' ? '(required for Custom Response)' : '(optional)'}
        </label>
        <textarea
          id="smart-reply-instructions"
          rows={2}
          maxLength={PHASE12_MAX_INSTRUCTIONS_CHARS}
          value={additionalInstructions}
          onChange={(event) => onAdditionalInstructionsChange(event.target.value)}
          disabled={loading}
          placeholder={
            objective === 'custom'
              ? 'Describe exactly what your reply should communicate...'
              : 'Optional guidance (e.g. mention I am available after 2 PM, keep under 4 sentences)...'
          }
          className="w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
        />
      </div>

      {/* Collapsible optional sender/recipient & conversation context */}
      <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)]">
        <button
          type="button"
          onClick={() => setShowContext((prev) => !prev)}
          aria-expanded={showContext}
          className="flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs font-semibold text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]"
        >
          <span className="inline-flex items-center gap-2">
            <UserCheck className="h-4 w-4 text-[var(--color-primary)]" aria-hidden="true" />
            <span>Optional sender, recipient &amp; conversation context</span>
          </span>
          {showContext ? (
            <ChevronUp className="h-4 w-4 text-[var(--color-text-muted)]" />
          ) : (
            <ChevronDown className="h-4 w-4 text-[var(--color-text-muted)]" />
          )}
        </button>

        {showContext && (
          <div className="space-y-3 border-t border-[var(--color-border)] p-3.5">
            {hasProfileOptions && (
              <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-2.5">
                <p className="text-xs font-medium text-[var(--color-text-primary)]">
                  Optional: include selected fields from your profile
                </p>
                <div className="mt-2 flex flex-wrap gap-4">
                  {profileDefaults.fullName && (
                    <Checkbox
                      id="sr-optin-name"
                      label={`Name (${profileDefaults.fullName})`}
                      checked={Boolean(profileOptIn.useName)}
                      onChange={(e) => onToggleProfileField('useName', e.target.checked)}
                      disabled={loading}
                    />
                  )}
                  {profileDefaults.jobTitle && (
                    <Checkbox
                      id="sr-optin-role"
                      label={`Role (${profileDefaults.jobTitle})`}
                      checked={Boolean(profileOptIn.useRole)}
                      onChange={(e) => onToggleProfileField('useRole', e.target.checked)}
                      disabled={loading}
                    />
                  )}
                  {profileDefaults.company && (
                    <Checkbox
                      id="sr-optin-org"
                      label={`Organization (${profileDefaults.company})`}
                      checked={Boolean(profileOptIn.useOrganization)}
                      onChange={(e) => onToggleProfileField('useOrganization', e.target.checked)}
                      disabled={loading}
                    />
                  )}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Input
                id="sr-sender-name"
                label="Your name (optional)"
                placeholder="e.g. Alex Rivera"
                value={personalization.sender_name || ''}
                onChange={(e) => onPersonalizationChange('sender_name', e.target.value)}
                disabled={loading}
              />
              <Input
                id="sr-recipient-name"
                label="Recipient name (optional)"
                placeholder="e.g. Jordan Lee"
                value={personalization.recipient_name || ''}
                onChange={(e) => onPersonalizationChange('recipient_name', e.target.value)}
                disabled={loading}
              />
              <Input
                id="sr-relationship"
                label="Relationship (optional)"
                placeholder="e.g. Client, Manager, Professor"
                value={personalization.relationship || ''}
                onChange={(e) => onPersonalizationChange('relationship', e.target.value)}
                disabled={loading}
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="sr-conversation-context"
                className="text-xs font-medium text-[var(--color-text-primary)]"
              >
                Conversation context (optional)
              </label>
              <textarea
                id="sr-conversation-context"
                rows={2}
                maxLength={PHASE12_MAX_CONTEXT_CHARS}
                value={conversationContext}
                onChange={(e) => onConversationContextChange(e.target.value)}
                disabled={loading}
                placeholder="Add any relevant background from earlier messages..."
                className="w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
              />
            </div>
          </div>
        )}
      </div>

      <AIContentPreview
        payload={payloadPreview}
        summaryLabel="Only the email content and optional fields you include are sent to Gemini."
      />

      <div className="flex flex-wrap items-center justify-end gap-2">
        <Button
          type="submit"
          loading={loading}
          disabled={loading}
          leftIcon={<Sparkles className="h-4 w-4" aria-hidden="true" />}
        >
          Generate Smart Reply
        </Button>
      </div>
    </form>
  );
}
