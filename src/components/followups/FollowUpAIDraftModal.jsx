import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  Check,
  Copy,
  FileEdit,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { Badge, Button, Input, Modal, Textarea } from '@/components/ui';
import followupService from '@/services/followupService';
import {
  FOLLOWUP_LENGTHS,
  FOLLOWUP_OBJECTIVES,
  FOLLOWUP_TONES,
  extractApiError,
} from '@/constants/phase18';

/**
 * Generates 1–3 truthful AI follow-up draft variations via Phase 9 AIService.
 * Never auto-sends. Supports inline editing, copy, regenerate, Compose handoff,
 * and optional handoff to ScheduleSendModal.
 */
export default function FollowUpAIDraftModal({
  open = false,
  onClose,
  followup,
  onScheduleDraft,
}) {
  const navigate = useNavigate();
  const [objective, setObjective] = useState('professional_followup');
  const [tone, setTone] = useState('professional');
  const [length, setLength] = useState('short');
  const [variationCount, setVariationCount] = useState(2);
  const [additionalInstructions, setAdditionalInstructions] = useState('');
  const [variations, setVariations] = useState([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [editedSubject, setEditedSubject] = useState('');
  const [editedBody, setEditedBody] = useState('');
  const [disclaimer, setDisclaimer] = useState('');
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const handleGenerate = async () => {
    if (!followup?.id) return;
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await followupService.generateDraft(followup.id, {
        objective,
        tone,
        length,
        variation_count: variationCount,
        additional_instructions: additionalInstructions.trim(),
        save_as_draft: false,
      });
      const list = res?.variations || [];
      setVariations(list);
      setSelectedIdx(0);
      if (list[0]) {
        setEditedSubject(list[0].subject || '');
        setEditedBody(list[0].body_text || '');
      }
      setDisclaimer(
        res?.disclaimer ||
          'AI-generated follow-up suggestion for review only. MailGenius never auto-sends AI drafts.',
      );
    } catch (err) {
      setErrorMsg(extractApiError(err, 'Failed to generate AI follow-up suggestion.').message);
    } finally {
      setLoading(false);
    }
  };

  const selectVariation = (index) => {
    setSelectedIdx(index);
    const chosen = variations[index];
    if (chosen) {
      setEditedSubject(chosen.subject || '');
      setEditedBody(chosen.body_text || '');
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(`Subject: ${editedSubject}\n\n${editedBody}`);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked in headless mode
    }
  };

  const handleInsertIntoCompose = () => {
    onClose?.();
    navigate('/app/email/compose', {
      state: {
        generatedEmail: {
          subject: editedSubject,
          body_text: editedBody,
          recipient_email: followup?.recipient_email || '',
          source: 'followup_ai',
        },
        recipientEmail: followup?.recipient_email || '',
        subject: editedSubject,
        bodyText: editedBody,
      },
    });
  };

  const handleOpenSchedule = () => {
    onScheduleDraft?.({
      followup,
      toEmails: followup?.recipient_email ? [followup.recipient_email] : [],
      subject: editedSubject,
      bodyText: editedBody,
    });
    onClose?.();
  };

  const activeVariation = variations[selectedIdx] || null;

  return (
    <Modal
      open={open}
      onClose={loading ? undefined : onClose}
      title="AI Follow-up Draft Suggestions"
      description={
        followup
          ? `Grounded draft suggestions for "${followup.subject}". Nothing is sent automatically.`
          : ''
      }
      size="lg"
      footer={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] text-[var(--color-text-muted)]">
            Review required — never auto-sends.
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>
              Close
            </Button>
            {activeVariation && (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCopy}
                  leftIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                >
                  {copied ? 'Copied' : 'Copy'}
                </Button>
                {onScheduleDraft && followup?.recipient_email && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleOpenSchedule}
                    leftIcon={<CalendarClock className="h-3.5 w-3.5" />}
                  >
                    Schedule Send
                  </Button>
                )}
                <Button
                  type="button"
                  size="sm"
                  onClick={handleInsertIntoCompose}
                  leftIcon={<FileEdit className="h-3.5 w-3.5" />}
                >
                  Insert into Compose
                </Button>
              </>
            )}
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <div className="sm:col-span-2">
            <label
              htmlFor="fup-ai-objective"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Objective
            </label>
            <select
              id="fup-ai-objective"
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              {FOLLOWUP_OBJECTIVES.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="fup-ai-tone"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Tone
            </label>
            <select
              id="fup-ai-tone"
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              {FOLLOWUP_TONES.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="fup-ai-length"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Length / Count
            </label>
            <div className="flex gap-1.5">
              <select
                id="fup-ai-length"
                value={length}
                onChange={(e) => setLength(e.target.value)}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs text-[var(--color-text-primary)]"
              >
                {FOLLOWUP_LENGTHS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <select
                aria-label="Variation count"
                value={variationCount}
                onChange={(e) => setVariationCount(Number(e.target.value))}
                className="h-9 w-16 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs text-[var(--color-text-primary)]"
              >
                <option value={1}>1</option>
                <option value={2}>2</option>
                <option value={3}>3</option>
              </select>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <div className="flex-1">
            <Input
              label="Optional instructions (grounded facts only)"
              placeholder="e.g. Mention availability on Thursday afternoon if helpful"
              value={additionalInstructions}
              onChange={(e) => setAdditionalInstructions(e.target.value)}
            />
          </div>
          <Button
            type="button"
            size="sm"
            loading={loading}
            onClick={handleGenerate}
            leftIcon={
              variations.length ? (
                <RefreshCw className="h-3.5 w-3.5" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )
            }
          >
            {variations.length ? 'Regenerate' : 'Generate Suggestions'}
          </Button>
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3 py-2 text-xs text-[var(--color-error-text)]"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {variations.length > 0 && (
          <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                {variations.map((v, i) => (
                  <Button
                    key={v.index || i}
                    type="button"
                    size="xs"
                    variant={selectedIdx === i ? 'primary' : 'outline'}
                    onClick={() => selectVariation(i)}
                  >
                    Option {i + 1}
                  </Button>
                ))}
              </div>
              <Badge variant="info">Draft Only · Not Sent</Badge>
            </div>

            {activeVariation?.objective_fit && (
              <p className="text-xs text-[var(--color-text-secondary)]">
                {activeVariation.objective_fit}
              </p>
            )}

            <Input
              label="Editable Subject"
              value={editedSubject}
              onChange={(e) => setEditedSubject(e.target.value)}
            />
            <Textarea
              label="Editable Draft Body"
              rows={7}
              value={editedBody}
              onChange={(e) => setEditedBody(e.target.value)}
            />

            {(activeVariation?.missing_context_notes || []).length > 0 && (
              <div className="rounded-[var(--radius-sm)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-2.5 text-xs text-[var(--color-warning-text)]">
                <p className="font-semibold">Details to verify before sending:</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {activeVariation.missing_context_notes.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </div>
            )}

            {disclaimer && (
              <p className="text-[11px] text-[var(--color-text-muted)]">{disclaimer}</p>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}
