import { useState } from 'react';
import { Plus, X } from 'lucide-react';
import { Button, Input, Textarea } from '@/components/ui';

const MAX_KEY_POINTS = 10;

/**
 * Context & key points inputs for Phase 10 AI email generation.
 */
export default function EmailContextForm({
  values,
  onChange,
  examplePurpose = '',
  validationError = '',
  disabled = false,
}) {
  const [draftPoint, setDraftPoint] = useState('');

  const addKeyPoint = () => {
    const trimmed = draftPoint.trim();
    if (!trimmed) return;
    if ((values.keyPoints || []).length >= MAX_KEY_POINTS) return;
    onChange('keyPoints', [...(values.keyPoints || []), trimmed]);
    setDraftPoint('');
  };

  const removeKeyPoint = (indexToRemove) => {
    onChange(
      'keyPoints',
      (values.keyPoints || []).filter((_, idx) => idx !== indexToRemove),
    );
  };

  const handleKeyPointKeyDown = (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      addKeyPoint();
    }
  };

  return (
    <div className="space-y-4">
      <Textarea
        id="ai-email-purpose"
        label="What should this email accomplish?"
        placeholder={
          examplePurpose ||
          'Describe your goal in plain language (e.g., Request a 20-minute meeting next Tuesday to review Q3 launch dates).'
        }
        rows={3}
        maxLength={600}
        value={values.purpose}
        onChange={(event) => onChange('purpose', event.target.value)}
        error={validationError}
        helperText="A plain-language goal alone is enough to generate — all context and personalization fields below are optional."
        disabled={disabled}
      />

      <Textarea
        id="ai-email-context"
        label="Background context (optional)"
        placeholder="Relevant history, prior conversation notes, dates, or reference numbers. Gemini will preserve exact facts without inventing missing details."
        rows={3}
        maxLength={4000}
        value={values.backgroundContext}
        onChange={(event) => onChange('backgroundContext', event.target.value)}
        disabled={disabled}
      />

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label htmlFor="ai-key-point-input" className="text-sm font-medium text-neutral-800">
            Key points to include (optional)
          </label>
          <span className="text-xs text-neutral-400">
            {(values.keyPoints || []).length}/{MAX_KEY_POINTS}
          </span>
        </div>

        <div className="flex gap-2">
          <div className="flex-1">
            <Input
              id="ai-key-point-input"
              placeholder="Add a key bullet point and press Enter..."
              maxLength={300}
              value={draftPoint}
              onChange={(event) => setDraftPoint(event.target.value)}
              onKeyDown={handleKeyPointKeyDown}
              disabled={disabled || (values.keyPoints || []).length >= MAX_KEY_POINTS}
            />
          </div>
          <Button
            type="button"
            variant="secondary"
            size="md"
            leftIcon={<Plus className="h-4 w-4" />}
            onClick={addKeyPoint}
            disabled={
              disabled ||
              !draftPoint.trim() ||
              (values.keyPoints || []).length >= MAX_KEY_POINTS
            }
          >
            Add
          </Button>
        </div>

        {(values.keyPoints || []).length > 0 && (
          <ul className="space-y-1.5 pt-1">
            {values.keyPoints.map((point, index) => (
              <li
                key={`${index}-${point.slice(0, 20)}`}
                className="flex items-start justify-between gap-2 rounded-lg border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs text-neutral-700"
              >
                <span className="min-w-0 flex-1 break-words">{point}</span>
                <button
                  type="button"
                  aria-label={`Remove key point ${index + 1}`}
                  disabled={disabled}
                  onClick={() => removeKeyPoint(index)}
                  className="shrink-0 rounded p-0.5 text-neutral-400 hover:bg-neutral-200 hover:text-neutral-700"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <Textarea
        id="ai-additional-instructions"
        label="Additional instructions (optional)"
        placeholder="Optional constraints such as length preference, specific call-to-action, or phrasing notes."
        rows={2}
        maxLength={2000}
        value={values.additionalInstructions}
        onChange={(event) => onChange('additionalInstructions', event.target.value)}
        disabled={disabled}
      />
    </div>
  );
}
