import { useEffect, useMemo, useState } from 'react';
import { AlertCircle, History, Sparkles } from 'lucide-react';
import { Dialog } from '@/components/ui';
import EmailGenerationForm from '@/components/ai/EmailGenerationForm';
import GenerationLoadingState from '@/components/ai/GenerationLoadingState';
import GenerationPreview from '@/components/ai/GenerationPreview';
import GenerationHistoryList from '@/components/ai/GenerationHistoryList';
import { buildGenerationRequestPayload } from '@/constants/emailGenerationCategories';
import { useAIEmailGeneration } from '@/hooks/useAIEmailGeneration';
import { useAIGenerationHistory } from '@/hooks/useAIGenerationHistory';
import { useAuth } from '@/hooks/useAuth';
import { profileService } from '@/services/profileService';
import { cn } from '@/utils/cn';

const INITIAL_FORM = {
  categoryGroup: 'general',
  category: 'general',
  communicationStyle: 'professional',
  variationCount: 1,
  purpose: '',
  backgroundContext: '',
  keyPoints: [],
  additionalInstructions: '',
  senderName: '',
  senderRole: '',
  senderOrganization: '',
  recipientName: '',
  recipientRole: '',
  recipientOrganization: '',
  relationship: '',
};

/**
 * Full Phase 10 AI Email Generator panel usable both standalone (/app/ai/generate)
 * and embedded inside ComposeEmail (modal/panel with TipTap editor insertion).
 */
export default function EmailGeneratorPanel({
  mode = 'standalone',
  draftId = null,
  hasExistingBody = false,
  onInsertAtCursor,
  onReplaceContent,
  onOpenInCompose,
  onClose,
}) {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState('generate');
  const [formValues, setFormValues] = useState(INITIAL_FORM);
  const [validationError, setValidationError] = useState('');
  const [profileDefaults, setProfileDefaults] = useState({
    fullName: user?.full_name || '',
    jobTitle: '',
    company: '',
  });
  const [profileOptIn, setProfileOptIn] = useState({
    useName: false,
    useRole: false,
    useOrganization: false,
  });
  const [pendingReplaceVariation, setPendingReplaceVariation] = useState(null);

  const history = useAIGenerationHistory({ autoFetch: activeTab === 'history', pageSize: 6 });

  const generation = useAIEmailGeneration({
    onSuccess: () => {
      if (activeTab === 'history') {
        history.refresh();
      }
    },
  });

  // Load optional Phase 6 profile fields purely for explicit user opt-in checkboxes.
  // Never auto-sends profile data until the user explicitly checks the box.
  useEffect(() => {
    let active = true;
    profileService
      .getProfile()
      .then((res) => {
        if (!active) return;
        const profile = res?.data?.profile || {};
        setProfileDefaults({
          fullName: profile.full_name || user?.full_name || '',
          jobTitle: profile.job_title || '',
          company: profile.company || '',
        });
      })
      .catch(() => {
        if (!active) return;
        setProfileDefaults((prev) => ({
          ...prev,
          fullName: prev.fullName || user?.full_name || '',
        }));
      });
    return () => {
      active = false;
    };
  }, [user?.full_name]);

  const handleFieldChange = (field, value) => {
    setFormValues((prev) => ({ ...prev, [field]: value }));
    if (validationError) {
      setValidationError('');
    }
    if (generation.error) {
      generation.clearError();
    }
  };

  const handleToggleProfileField = (optInKey, checked) => {
    setProfileOptIn((prev) => ({ ...prev, [optInKey]: checked }));
    if (optInKey === 'useName') {
      handleFieldChange('senderName', checked ? profileDefaults.fullName : '');
    } else if (optInKey === 'useRole') {
      handleFieldChange('senderRole', checked ? profileDefaults.jobTitle : '');
    } else if (optInKey === 'useOrganization') {
      handleFieldChange('senderOrganization', checked ? profileDefaults.company : '');
    }
  };

  const payloadPreview = useMemo(
    () => buildGenerationRequestPayload(formValues, { draftId }),
    [draftId, formValues],
  );

  const validateBeforeSubmit = () => {
    const hasGoal = Boolean(
      formValues.purpose.trim() ||
        formValues.backgroundContext.trim() ||
        formValues.additionalInstructions.trim() ||
        (formValues.keyPoints || []).some((point) => String(point).trim()),
    );
    if (!hasGoal) {
      setValidationError(
        'Describe what this email should accomplish, or provide context or at least one key point.',
      );
      return false;
    }
    setValidationError('');
    return true;
  };

  const handleGenerate = async () => {
    if (!validateBeforeSubmit()) return;
    await generation.generate(payloadPreview);
  };

  const handleRegenerate = async () => {
    if (!validateBeforeSubmit()) return;
    await generation.regenerate(payloadPreview);
  };

  const handleGenerateAlternative = async () => {
    if (!validateBeforeSubmit()) return;
    await generation.regenerate(
      payloadPreview,
      'Offer a distinctly structured and phrased alternative while preserving every supplied fact.',
    );
  };

  const handleRequestReplace = (variation) => {
    if (hasExistingBody) {
      setPendingReplaceVariation(variation);
      return;
    }
    onReplaceContent?.(variation);
  };

  const handleConfirmReplace = () => {
    if (pendingReplaceVariation) {
      onReplaceContent?.(pendingReplaceVariation);
      setPendingReplaceVariation(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-200 pb-2.5">
        <div role="tablist" aria-label="AI Email Generator views" className="flex items-center gap-1.5">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'generate'}
            onClick={() => setActiveTab('generate')}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
              activeTab === 'generate'
                ? 'bg-primary-50 text-primary-700'
                : 'text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900',
            )}
          >
            <Sparkles className="h-3.5 w-3.5" />
            Generate Email
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'history'}
            onClick={() => setActiveTab('history')}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
              activeTab === 'history'
                ? 'bg-primary-50 text-primary-700'
                : 'text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900',
            )}
          >
            <History className="h-3.5 w-3.5" />
            Generation History
          </button>
        </div>
      </div>

      {activeTab === 'history' ? (
        <GenerationHistoryList
          items={history.items}
          count={history.count}
          page={history.page}
          totalPages={history.totalPages}
          categoryGroup={history.categoryGroup}
          onChangeCategoryGroup={history.setCategoryGroup}
          onChangePage={history.setPage}
          onRefresh={history.refresh}
          isLoading={history.isLoading}
          error={history.error}
        />
      ) : (
        <div className="space-y-5">
          <EmailGenerationForm
            values={formValues}
            onChange={handleFieldChange}
            profileDefaults={profileDefaults}
            profileOptIn={profileOptIn}
            onToggleProfileField={handleToggleProfileField}
            payloadPreview={payloadPreview}
            validationError={validationError}
            isGenerating={generation.isGenerating}
            onSubmit={handleGenerate}
          />

          {generation.error && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-danger-200 bg-danger-50 p-3.5 text-xs text-danger-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger-600" />
              <div className="min-w-0 flex-1">
                <p className="font-semibold">Email generation failed</p>
                <p className="mt-0.5">{generation.error}</p>
              </div>
            </div>
          )}

          {generation.isGenerating && (
            <GenerationLoadingState variationCount={formValues.variationCount} />
          )}

          {!generation.isGenerating && generation.selectedVariation && (
            <GenerationPreview
              result={generation.result}
              variations={generation.variations}
              selectedIndex={generation.selectedIndex}
              onSelectVariation={generation.setSelectedIndex}
              mode={mode}
              hasExistingBody={hasExistingBody}
              isGenerating={generation.isGenerating}
              onInsertAtCursor={(variation) => onInsertAtCursor?.(variation)}
              onRequestReplace={handleRequestReplace}
              onOpenInCompose={(variation) => onOpenInCompose?.(variation)}
              onRegenerate={handleRegenerate}
              onGenerateAlternative={handleGenerateAlternative}
              onCancel={onClose || generation.reset}
            />
          )}
        </div>
      )}

      <Dialog
        open={Boolean(pendingReplaceVariation)}
        onClose={() => setPendingReplaceVariation(null)}
        title="Replace existing email body?"
        description="Your composer already contains text. Replacing will overwrite the current email body with the selected AI-generated draft while keeping your subject line, recipients, and attachments unchanged."
        confirmLabel="Replace body"
        cancelLabel="Keep existing"
        intent="primary"
        onConfirm={handleConfirmReplace}
      />
    </div>
  );
}
