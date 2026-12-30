import { useMemo, useState } from 'react';
import { Dialog } from '@/components/ui';
import SmartReplyForm from '@/components/ai/SmartReplyForm';
import SmartReplyResults from '@/components/ai/SmartReplyResults';
import AIProcessingState from '@/components/ai/AIProcessingState';
import AIErrorState from '@/components/ai/AIErrorState';
import { useSmartReply } from '@/hooks/useSmartReply';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import { PHASE12_MIN_EMAIL_CHARS } from '@/constants/phase12Tools';

/**
 * Complete Smart Reply workspace orchestrating input, optional profile opt-in,
 * real Gemini generation, result comparison, and safe Compose insertion.
 */
export default function SmartReplyPanel({
  mode = 'standalone',
  initialEmailContent = '',
  draftId = null,
  hasExistingBody = false,
  editorRevision = 0,
  onInsertReply = null,
  onReplaceReply = null,
}) {
  const userProfile = useOptionalUserProfile();
  const profile = userProfile?.profile ?? null;
  const profileDefaults = {
    fullName: profile?.full_name || '',
    jobTitle: profile?.job_title || '',
    company: profile?.company || '',
  };

  const [emailContent, setEmailContent] = useState(initialEmailContent);
  const [objective, setObjective] = useState('positive_response');
  const [variationCount, setVariationCount] = useState(2);
  const [conversationContext, setConversationContext] = useState('');
  const [additionalInstructions, setAdditionalInstructions] = useState('');
  const [personalization, setPersonalization] = useState({});
  const [profileOptIn, setProfileOptIn] = useState({
    useName: false,
    useRole: false,
    useOrganization: false,
  });
  const [validationError, setValidationError] = useState('');
  const [requestRevision, setRequestRevision] = useState(editorRevision);
  const [pendingReplaceReply, setPendingReplaceReply] = useState(null);

  const { loading, result, error, generate, cancel, reset } = useSmartReply();

  const handleToggleProfileField = (optKey, checked) => {
    setProfileOptIn((prev) => ({ ...prev, [optKey]: checked }));
    if (optKey === 'useName') {
      setPersonalization((prev) => ({
        ...prev,
        sender_name: checked ? profileDefaults.fullName : '',
      }));
    } else if (optKey === 'useRole') {
      setPersonalization((prev) => ({
        ...prev,
        sender_role: checked ? profileDefaults.jobTitle : '',
      }));
    } else if (optKey === 'useOrganization') {
      setPersonalization((prev) => ({
        ...prev,
        sender_organization: checked ? profileDefaults.company : '',
      }));
    }
  };

  const buildPayload = (alternativeAngle = '') => {
    const payload = {
      email_content: emailContent.trim(),
      objective,
      variation_count: variationCount,
    };
    if (conversationContext.trim()) {
      payload.conversation_context = conversationContext.trim();
    }
    if (additionalInstructions.trim()) {
      payload.additional_instructions = additionalInstructions.trim();
    }
    Object.entries(personalization).forEach(([key, val]) => {
      if (typeof val === 'string' && val.trim()) {
        payload[key] = val.trim();
      }
    });
    if (alternativeAngle) {
      payload.alternative_angle = alternativeAngle;
    }
    if (draftId) {
      payload.draft_id = draftId;
    }
    return payload;
  };

  const payloadPreview = useMemo(
    () => buildPayload(),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [emailContent, objective, variationCount, conversationContext, additionalInstructions, personalization, draftId],
  );

  const runGeneration = async (alternativeAngle = '') => {
    if (emailContent.trim().length < PHASE12_MIN_EMAIL_CHARS) {
      setValidationError(
        `Please paste at least ${PHASE12_MIN_EMAIL_CHARS} characters of the incoming email.`,
      );
      return;
    }
    if (objective === 'custom' && !additionalInstructions.trim()) {
      setValidationError('Please enter additional instructions for a Custom Response.');
      return;
    }
    setValidationError('');
    setRequestRevision(editorRevision);
    await generate(buildPayload(alternativeAngle));
  };

  const staleWarning = mode === 'compose' && Boolean(result) && editorRevision !== requestRevision;

  const handleRequestReplace = (reply) => {
    if (staleWarning) return;
    if (hasExistingBody) {
      setPendingReplaceReply(reply);
    } else {
      onReplaceReply?.(reply);
    }
  };

  return (
    <div className="space-y-5">
      <SmartReplyForm
        emailContent={emailContent}
        onEmailContentChange={(val) => {
          setEmailContent(val);
          if (validationError) setValidationError('');
        }}
        objective={objective}
        onObjectiveChange={setObjective}
        variationCount={variationCount}
        onVariationCountChange={setVariationCount}
        conversationContext={conversationContext}
        onConversationContextChange={setConversationContext}
        additionalInstructions={additionalInstructions}
        onAdditionalInstructionsChange={setAdditionalInstructions}
        personalization={personalization}
        onPersonalizationChange={(field, val) =>
          setPersonalization((prev) => ({ ...prev, [field]: val }))
        }
        profileDefaults={profileDefaults}
        profileOptIn={profileOptIn}
        onToggleProfileField={handleToggleProfileField}
        payloadPreview={payloadPreview}
        validationError={validationError}
        loading={loading}
        onSubmit={() => runGeneration('')}
        onClear={() => {
          setEmailContent('');
          setValidationError('');
          reset();
        }}
      />

      {loading && (
        <AIProcessingState
          title="Generating Smart Replies..."
          description="Crafting context-aware reply variations using Gemini without inventing facts."
          onCancel={cancel}
        />
      )}

      <AIErrorState error={error} onRetry={() => runGeneration('')} />

      {!loading && result && (
        <SmartReplyResults
          result={result}
          mode={mode}
          staleWarning={staleWarning}
          loading={loading}
          onRegenerate={() => runGeneration('')}
          onGenerateAlternative={() =>
            runGeneration('Offer fresh alternative phrasing and structure while preserving exact facts.')
          }
          onInsertReply={(reply) => onInsertReply?.(reply)}
          onReplaceReply={mode === 'compose' ? handleRequestReplace : null}
        />
      )}

      <Dialog
        open={Boolean(pendingReplaceReply)}
        onClose={() => setPendingReplaceReply(null)}
        onConfirm={() => {
          if (pendingReplaceReply) {
            onReplaceReply?.(pendingReplaceReply);
          }
          setPendingReplaceReply(null);
        }}
        title="Replace existing email body?"
        description="Your current Compose Email body will be replaced with the selected Smart Reply. Your subject line, recipients, draft ID, and attachments will remain unchanged."
        confirmLabel="Replace body"
        cancelLabel="Cancel"
      />
    </div>
  );
}
