import {
  VOICE_EMAIL_FORMALITIES,
  VOICE_EMAIL_LENGTHS,
  VOICE_EMAIL_PURPOSES,
  VOICE_EMAIL_TONES,
} from '@/constants/phase17';
import { Checkbox, Input } from '@/components/ui';

export default function VoiceEmailOptions({ options, onChange }) {
  const set = (key, value) => onChange({ ...options, [key]: value });

  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label htmlFor="voice-purpose" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Purpose
          </label>
          <select
            id="voice-purpose"
            value={options.purpose}
            onChange={(e) => set('purpose', e.target.value)}
            className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text)]"
          >
            {VOICE_EMAIL_PURPOSES.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="voice-tone" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Tone
          </label>
          <select
            id="voice-tone"
            value={options.tone}
            onChange={(e) => set('tone', e.target.value)}
            className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text)]"
          >
            {VOICE_EMAIL_TONES.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="voice-formality" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Formality
          </label>
          <select
            id="voice-formality"
            value={options.formality}
            onChange={(e) => set('formality', e.target.value)}
            className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text)]"
          >
            {VOICE_EMAIL_FORMALITIES.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="voice-length" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Length
          </label>
          <select
            id="voice-length"
            value={options.length}
            onChange={(e) => set('length', e.target.value)}
            className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text)]"
          >
            {VOICE_EMAIL_LENGTHS.map((l) => (
              <option key={l.id} value={l.id}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="voice-recipient-ctx" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Recipient Context (Optional)
          </label>
          <Input
            id="voice-recipient-ctx"
            value={options.recipientContext}
            onChange={(e) => set('recipientContext', e.target.value)}
            placeholder="e.g., Dr. Rao, Computer Science Advisor"
            maxLength={600}
          />
        </div>
        <div>
          <label htmlFor="voice-extra-instructions" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
            Extra Notes (Optional)
          </label>
          <Input
            id="voice-extra-instructions"
            value={options.additionalInstructions}
            onChange={(e) => set('additionalInstructions', e.target.value)}
            placeholder="e.g., Keep greeting warm and ask for next-week slots"
            maxLength={1000}
          />
        </div>
      </div>

      <Checkbox
        id="voice-include-subject"
        checked={options.includeSubject}
        onChange={(checkedOrEvent) =>
          set(
            'includeSubject',
            typeof checkedOrEvent === 'boolean'
              ? checkedOrEvent
              : Boolean(checkedOrEvent?.target?.checked),
          )
        }
        label="Generate a suggested subject line"
      />
    </div>
  );
}
