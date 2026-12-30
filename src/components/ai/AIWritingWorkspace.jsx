import { useCallback, useEffect, useState } from 'react';
import { History, Sparkles, Wand2 } from 'lucide-react';
import { Button, Textarea } from '@/components/ui';
import WritingActionSelector from '@/components/ai/WritingActionSelector';
import WritingInput from '@/components/ai/WritingInput';
import RewriteOptions from '@/components/ai/RewriteOptions';
import GrammarModeSelector from '@/components/ai/GrammarModeSelector';
import ToneSelector from '@/components/ai/ToneSelector';
import ToneIntensitySelector from '@/components/ai/ToneIntensitySelector';
import ShorteningOptions from '@/components/ai/ShorteningOptions';
import ExpansionOptions from '@/components/ai/ExpansionOptions';
import AIWritingLoadingState from '@/components/ai/AIWritingLoadingState';
import AIWritingErrorState from '@/components/ai/AIWritingErrorState';
import AIWritingResult from '@/components/ai/AIWritingResult';
import EditorInsertionDialog from '@/components/ai/EditorInsertionDialog';
import WritingHistoryList from '@/components/ai/WritingHistoryList';
import { useAIWritingTool } from '@/hooks/useAIWritingTool';
import { useAIWritingHistory } from '@/hooks/useAIWritingHistory';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import {
  TONE_PRESETS,
  WRITING_MAX_INSTRUCTIONS_CHARS,
  WRITING_MAX_TEXT_CHARS,
  WRITING_MIN_TEXT_CHARS,
  WRITING_TOOL_MAP,
} from '@/constants/writingTools';
import { cn } from '@/utils/cn';

const VALID_TONE_IDS = new Set(TONE_PRESETS.map((item) => item.id));

/**
 * Reusable Phase 11 AI Email Improvement Workspace.
 * Works identically in:
 * - Standalone tool pages (/app/ai/{rewrite,grammar,tone,shorten,expand,improve})
 * - Embedded Compose Email modal with TipTap selection awareness and stale-edit protection
 */
export default function AIWritingWorkspace({
  initialTool = 'rewrite',
  onToolChange = null,
  mode = 'standalone',
  initialText = '',
  fullBodyText = '',
  selectionScope = 'standalone',
  onSwitchToFullBody = null,
  draftId = null,
  editorRevision = 0,
  onReplaceContent = null,
  onInsertContent = null,
  onOpenInCompose = null,
  onClose = null,
}) {
  const { showToast } = useToast();
  const userProfile = useOptionalUserProfile();
  const preferredTone = userProfile?.preferences?.default_email_tone || 'professional';
  const defaultTone = VALID_TONE_IDS.has(preferredTone) ? preferredTone : 'professional';

  const [activeTab, setActiveTab] = useState('workspace');
  const [activeTool, setActiveTool] = useState(initialTool);
  const [emailText, setEmailText] = useState(initialText);
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  // Operation-specific options
  const [rewriteObjective, setRewriteObjective] = useState('professional');
  const [grammarMode, setGrammarMode] = useState('complete_proofreading');
  const [targetTone, setTargetTone] = useState(defaultTone);
  const [toneIntensity, setToneIntensity] = useState('balanced');
  const [shortenMode, setShortenMode] = useState('shorter_25');
  const [shortenPreserveTone, setShortenPreserveTone] = useState('');
  const [expandMode, setExpandMode] = useState('slightly_expand');
  const [improveAction, setImproveAction] = useState('improve_clarity');

  const [validationError, setValidationError] = useState('');
  const [instructionsError, setInstructionsError] = useState('');
  const [replaceDialogOpen, setReplaceDialogOpen] = useState(false);
  const [historyFilter, setHistoryFilter] = useState('');

  const { loading, error, result, lastRequestMeta, runTool, cancel, clearError } =
    useAIWritingTool();

  const history = useAIWritingHistory({
    operation: historyFilter,
    pageSize: 8,
    enabled: activeTab === 'history',
  });

  // Sync activeTool when route prop changes on standalone tool pages
  useEffect(() => {
    setActiveTool(initialTool);
  }, [initialTool]);

  // Sync initialText when modal re-opens with new editor selection/body
  useEffect(() => {
    if (mode === 'compose') {
      setEmailText(initialText);
    }
  }, [initialText, mode]);

  const handleSelectTool = (nextTool) => {
    setActiveTool(nextTool);
    setValidationError('');
    setInstructionsError('');
    clearError();
    onToolChange?.(nextTool);
  };

  const buildPayload = useCallback(() => {
    const base = {
      email_text: emailText.trim(),
      additional_instructions: additionalInstructions.trim(),
      ...(draftId ? { draft_id: draftId } : {}),
    };

    switch (activeTool) {
      case 'rewrite':
        return { ...base, objective: rewriteObjective };
      case 'grammar':
        return { ...base, mode: grammarMode };
      case 'tone':
        return { ...base, target_tone: targetTone, tone_intensity: toneIntensity };
      case 'shorten':
        return { ...base, mode: shortenMode, preserve_tone: shortenPreserveTone };
      case 'expand':
        return { ...base, mode: expandMode };
      case 'improve':
        return { ...base, action: improveAction };
      default:
        return base;
    }
  }, [
    activeTool,
    emailText,
    additionalInstructions,
    draftId,
    rewriteObjective,
    grammarMode,
    targetTone,
    toneIntensity,
    shortenMode,
    shortenPreserveTone,
    expandMode,
    improveAction,
  ]);

  const validateBeforeSubmit = () => {
    const trimmed = emailText.trim();
    if (!trimmed) {
      setValidationError('Please enter or paste email content to improve.');
      return false;
    }
    if (trimmed.length < WRITING_MIN_TEXT_CHARS) {
      setValidationError(
        `Please enter at least ${WRITING_MIN_TEXT_CHARS} characters of email content.`,
      );
      return false;
    }
    if (trimmed.length > WRITING_MAX_TEXT_CHARS) {
      setValidationError(
        `Email content exceeds the maximum limit of ${WRITING_MAX_TEXT_CHARS.toLocaleString()} characters.`,
      );
      return false;
    }
    if (activeTool === 'rewrite' && rewriteObjective === 'custom' && !additionalInstructions.trim()) {
      setInstructionsError('Please enter custom rewrite instructions.');
      return false;
    }
    setValidationError('');
    setInstructionsError('');
    return true;
  };

  const handleSubmit = async (e) => {
    e?.preventDefault?.();
    if (!validateBeforeSubmit()) return;

    const payload = buildPayload();
    await runTool({
      tool: activeTool,
      payload,
      sourceSnapshot: payload.email_text,
      editorRevision,
      forceNewKey: true,
    });
  };

  const handleGenerateAgain = async () => {
    if (!validateBeforeSubmit()) return;
    const payload = buildPayload();
    await runTool({
      tool: activeTool,
      payload,
      sourceSnapshot: payload.email_text,
      editorRevision,
      forceNewKey: true,
    });
  };

  const handleConfirmReplace = () => {
    setReplaceDialogOpen(false);
    if (!result) return;

    if (mode === 'compose') {
      onReplaceContent?.(result);
    } else {
      setEmailText(result.improved_text);
      showToast({
        title: 'Original input updated',
        description: 'You can refine the updated email further or open it in Compose.',
        variant: 'success',
        duration: 2200,
      });
    }
  };

  const handleUseFullEmail = () => {
    if (fullBodyText) {
      setEmailText(fullBodyText);
      setValidationError('');
      onSwitchToFullBody?.();
    }
  };

  // Detect if the Compose editor changed while or after the AI call ran
  const staleEditorChanged =
    mode === 'compose' &&
    Boolean(result) &&
    lastRequestMeta?.editorRevision !== null &&
    lastRequestMeta?.editorRevision !== undefined &&
    editorRevision !== lastRequestMeta.editorRevision;

  const toolMeta = WRITING_TOOL_MAP[activeTool] || WRITING_TOOL_MAP.rewrite;

  return (
    <div className="space-y-4">
      {/* Mode tabs: Workspace vs History */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-border)] pb-3">
        <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-1">
          <button
            type="button"
            onClick={() => setActiveTab('workspace')}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1 text-xs font-medium transition-colors',
              activeTab === 'workspace'
                ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-xs'
                : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
            )}
          >
            <Wand2 className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>Writing Toolkit</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('history')}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1 text-xs font-medium transition-colors',
              activeTab === 'history'
                ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-xs'
                : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
            )}
          >
            <History className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>History</span>
          </button>
        </div>

        <p className="text-xs text-[var(--color-text-muted)]">{toolMeta.description}</p>
      </div>

      {activeTab === 'history' ? (
        <WritingHistoryList
          items={history.items}
          count={history.count}
          page={history.page}
          pageSize={history.pageSize}
          operationFilter={historyFilter}
          onChangeOperationFilter={setHistoryFilter}
          onPageChange={history.setPage}
          loading={history.loading}
          error={history.error}
          onRefresh={history.refresh}
        />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <WritingActionSelector
            activeTool={activeTool}
            onSelectTool={handleSelectTool}
            improveAction={improveAction}
            onSelectImproveAction={setImproveAction}
            disabled={loading}
            compact={mode === 'compose'}
          />

          <WritingInput
            value={emailText}
            onChange={(val) => {
              setEmailText(val);
              if (validationError) setValidationError('');
            }}
            disabled={loading}
            error={validationError}
            selectionScope={mode === 'compose' ? selectionScope : 'standalone'}
            hasFullEmailAvailable={Boolean(fullBodyText && fullBodyText !== emailText)}
            onUseFullEmail={handleUseFullEmail}
          />

          {/* Tool-specific configuration panel */}
          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 space-y-3">
            {activeTool === 'rewrite' && (
              <RewriteOptions
                objective={rewriteObjective}
                onChangeObjective={(val) => {
                  setRewriteObjective(val);
                  setInstructionsError('');
                }}
                additionalInstructions={additionalInstructions}
                onChangeInstructions={(val) => {
                  setAdditionalInstructions(val);
                  if (instructionsError) setInstructionsError('');
                }}
                instructionsError={instructionsError}
                disabled={loading}
              />
            )}

            {activeTool === 'grammar' && (
              <GrammarModeSelector
                mode={grammarMode}
                onChangeMode={setGrammarMode}
                disabled={loading}
              />
            )}

            {activeTool === 'tone' && (
              <div className="space-y-3">
                <ToneSelector
                  tone={targetTone}
                  onChangeTone={setTargetTone}
                  disabled={loading}
                />
                <ToneIntensitySelector
                  intensity={toneIntensity}
                  onChangeIntensity={setToneIntensity}
                  disabled={loading}
                />
              </div>
            )}

            {activeTool === 'shorten' && (
              <ShorteningOptions
                mode={shortenMode}
                onChangeMode={setShortenMode}
                preserveTone={shortenPreserveTone}
                onChangePreserveTone={setShortenPreserveTone}
                disabled={loading}
              />
            )}

            {activeTool === 'expand' && (
              <ExpansionOptions
                mode={expandMode}
                onChangeMode={setExpandMode}
                disabled={loading}
              />
            )}

            {activeTool !== 'rewrite' && (
              <Textarea
                id="ai-writing-additional-instructions"
                label="Additional instructions (optional)"
                placeholder="Optional constraints, e.g., keep my bullet list or preserve British spelling..."
                value={additionalInstructions}
                onChange={(e) => setAdditionalInstructions(e.target.value)}
                rows={2}
                maxLength={WRITING_MAX_INSTRUCTIONS_CHARS}
                disabled={loading}
              />
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] text-[var(--color-text-muted)]">
              Subject line, recipients, and attachments are never modified automatically.
            </p>
            <div className="flex items-center gap-2">
              {mode === 'compose' && typeof onClose === 'function' && (
                <Button type="button" size="sm" variant="ghost" onClick={onClose}>
                  Cancel
                </Button>
              )}
              <Button
                type="submit"
                size="sm"
                loading={loading}
                disabled={loading}
                leftIcon={<Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                {toolMeta.actionLabel}
              </Button>
            </div>
          </div>

          {loading && (
            <AIWritingLoadingState toolLabel={toolMeta.label} onCancel={cancel} />
          )}

          {!loading && error && (
            <AIWritingErrorState error={error} onRetry={handleSubmit} />
          )}

          {!loading && result && (
            <AIWritingResult
              result={result}
              mode={mode}
              selectionScope={mode === 'compose' ? selectionScope : 'standalone'}
              loading={loading}
              staleEditorChanged={staleEditorChanged}
              onCopyOriginal={() =>
                showToast({
                  title: 'Original email copied',
                  variant: 'success',
                  duration: 1800,
                })
              }
              onCopyImproved={() =>
                showToast({
                  title: 'Improved email copied',
                  variant: 'success',
                  duration: 1800,
                })
              }
              onReplaceOriginal={() => setReplaceDialogOpen(true)}
              onInsertImproved={() => onInsertContent?.(result)}
              onOpenInCompose={() => onOpenInCompose?.(result)}
              onGenerateAgain={handleGenerateAgain}
              onBackToEditor={mode === 'compose' ? onClose : null}
            />
          )}
        </form>
      )}

      <EditorInsertionDialog
        open={replaceDialogOpen}
        onClose={() => setReplaceDialogOpen(false)}
        onConfirm={handleConfirmReplace}
        selectionScope={selectionScope}
        mode={mode}
      />
    </div>
  );
}
