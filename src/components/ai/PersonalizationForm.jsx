import { useState } from 'react';
import { Eye, EyeOff, ShieldCheck, Trash2, UserCheck } from 'lucide-react';
import { Button, Checkbox, Input } from '@/components/ui';
import { PERSONALIZATION_FIELD_META } from '@/constants/emailGenerationCategories';

/**
 * Context-aware personalization controls with explicit opt-in from Phase 6 profile
 * and a transparent live preview of the exact payload that will be sent to Gemini.
 */
export default function PersonalizationForm({
  values,
  onChange,
  profileDefaults = {},
  profileOptIn,
  onToggleProfileField,
  payloadPreview = {},
  disabled = false,
}) {
  const [showPayloadPreview, setShowPayloadPreview] = useState(false);

  const hasProfileOptions = Boolean(
    profileDefaults.fullName || profileDefaults.jobTitle || profileDefaults.company,
  );

  const clearField = (fieldKey, optInKey = null) => {
    onChange(fieldKey, '');
    if (optInKey && profileOptIn?.[optInKey]) {
      onToggleProfileField(optInKey, false);
    }
  };

  const clearAllOptional = () => {
    onChange('senderName', '');
    onChange('senderRole', '');
    onChange('senderOrganization', '');
    onChange('recipientName', '');
    onChange('recipientRole', '');
    onChange('recipientOrganization', '');
    onChange('relationship', '');
    if (profileOptIn?.useName) onToggleProfileField('useName', false);
    if (profileOptIn?.useRole) onToggleProfileField('useRole', false);
    if (profileOptIn?.useOrganization) onToggleProfileField('useOrganization', false);
  };

  const personalizationPreviewEntries = Object.entries(payloadPreview).filter(
    ([key]) => key in PERSONALIZATION_FIELD_META,
  );

  return (
    <div className="space-y-4 rounded-xl border border-neutral-200 bg-neutral-50/70 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-1.5 text-sm font-semibold text-neutral-900">
            <UserCheck className="h-4 w-4 text-primary-600" />
            Personalization &amp; Context Controls
          </h3>
          <p className="mt-0.5 text-xs text-neutral-500">
            Only the non-empty fields you explicitly include below are sent to Gemini. Account credentials and private settings are never shared.
          </p>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          leftIcon={<Trash2 className="h-3.5 w-3.5" />}
          onClick={clearAllOptional}
          disabled={disabled}
        >
          Clear optional fields
        </Button>
      </div>

      {hasProfileOptions && (
        <div className="rounded-lg border border-primary-200/80 bg-white px-3 py-2.5">
          <p className="text-xs font-semibold text-neutral-800">
            Optional: Include fields from your MailGenius profile
          </p>
          <p className="mt-0.5 text-[11px] text-neutral-500">
            Select only what you want included in this email. Uncheck at any time to remove.
          </p>
          <div className="mt-2 flex flex-wrap gap-4">
            {profileDefaults.fullName && (
              <Checkbox
                id="optin-profile-name"
                label={`Name (${profileDefaults.fullName})`}
                checked={Boolean(profileOptIn?.useName)}
                onChange={(event) => onToggleProfileField('useName', event.target.checked)}
                disabled={disabled}
              />
            )}
            {profileDefaults.jobTitle && (
              <Checkbox
                id="optin-profile-role"
                label={`Role (${profileDefaults.jobTitle})`}
                checked={Boolean(profileOptIn?.useRole)}
                onChange={(event) => onToggleProfileField('useRole', event.target.checked)}
                disabled={disabled}
              />
            )}
            {profileDefaults.company && (
              <Checkbox
                id="optin-profile-org"
                label={`Organization (${profileDefaults.company})`}
                checked={Boolean(profileOptIn?.useOrganization)}
                onChange={(event) => onToggleProfileField('useOrganization', event.target.checked)}
                disabled={disabled}
              />
            )}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="space-y-1">
          <div className="flex items-center justify-between">
            <label htmlFor="ai-sender-name" className="text-xs font-medium text-neutral-700">
              Sender name
            </label>
            {values.senderName && (
              <button
                type="button"
                onClick={() => clearField('senderName', 'useName')}
                className="text-[11px] text-neutral-400 hover:text-neutral-700"
                disabled={disabled}
              >
                Remove
              </button>
            )}
          </div>
          <Input
            id="ai-sender-name"
            placeholder="e.g. Alex Rivera"
            maxLength={160}
            value={values.senderName}
            onChange={(event) => onChange('senderName', event.target.value)}
            disabled={disabled}
          />
        </div>

        <div className="space-y-1">
          <div className="flex items-center justify-between">
            <label htmlFor="ai-sender-role" className="text-xs font-medium text-neutral-700">
              Sender role
            </label>
            {values.senderRole && (
              <button
                type="button"
                onClick={() => clearField('senderRole', 'useRole')}
                className="text-[11px] text-neutral-400 hover:text-neutral-700"
                disabled={disabled}
              >
                Remove
              </button>
            )}
          </div>
          <Input
            id="ai-sender-role"
            placeholder="e.g. Product Manager"
            maxLength={160}
            value={values.senderRole}
            onChange={(event) => onChange('senderRole', event.target.value)}
            disabled={disabled}
          />
        </div>

        <div className="space-y-1">
          <div className="flex items-center justify-between">
            <label htmlFor="ai-sender-org" className="text-xs font-medium text-neutral-700">
              Sender organization
            </label>
            {values.senderOrganization && (
              <button
                type="button"
                onClick={() => clearField('senderOrganization', 'useOrganization')}
                className="text-[11px] text-neutral-400 hover:text-neutral-700"
                disabled={disabled}
              >
                Remove
              </button>
            )}
          </div>
          <Input
            id="ai-sender-org"
            placeholder="e.g. Northstar Labs"
            maxLength={160}
            value={values.senderOrganization}
            onChange={(event) => onChange('senderOrganization', event.target.value)}
            disabled={disabled}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Input
          id="ai-recipient-name"
          label="Recipient name"
          placeholder="e.g. Dr. Maya Patel"
          maxLength={160}
          value={values.recipientName}
          onChange={(event) => onChange('recipientName', event.target.value)}
          disabled={disabled}
        />
        <Input
          id="ai-recipient-role"
          label="Recipient role"
          placeholder="e.g. Engineering Director"
          maxLength={160}
          value={values.recipientRole}
          onChange={(event) => onChange('recipientRole', event.target.value)}
          disabled={disabled}
        />
        <Input
          id="ai-recipient-org"
          label="Recipient organization"
          placeholder="e.g. Acme Corp"
          maxLength={160}
          value={values.recipientOrganization}
          onChange={(event) => onChange('recipientOrganization', event.target.value)}
          disabled={disabled}
        />
        <Input
          id="ai-relationship"
          label="Relationship"
          placeholder="e.g. Client, Professor, Hiring Manager"
          maxLength={160}
          value={values.relationship}
          onChange={(event) => onChange('relationship', event.target.value)}
          disabled={disabled}
        />
      </div>

      <div className="border-t border-neutral-200 pt-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs text-neutral-600">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            <span>
              {personalizationPreviewEntries.length > 0
                ? `${personalizationPreviewEntries.length} personalization field${personalizationPreviewEntries.length === 1 ? '' : 's'} selected for Gemini`
                : 'No personal identity fields included'}
            </span>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            leftIcon={
              showPayloadPreview ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />
            }
            onClick={() => setShowPayloadPreview((prev) => !prev)}
          >
            {showPayloadPreview ? 'Hide data sent to Gemini' : 'Preview data sent to Gemini'}
          </Button>
        </div>

        {showPayloadPreview && (
          <div
            data-testid="gemini-payload-preview"
            className="mt-2.5 rounded-lg border border-neutral-200 bg-white p-3"
          >
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-neutral-500">
              Exact Payload Sent to Server &amp; Gemini
            </p>
            <pre className="max-h-48 overflow-auto rounded bg-neutral-900 p-2.5 text-[11px] leading-relaxed text-neutral-100">
              {JSON.stringify(payloadPreview, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
