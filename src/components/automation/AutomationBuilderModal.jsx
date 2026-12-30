import { useEffect, useState } from 'react';
import { AlertTriangle, Plus, ShieldAlert, Trash2, Workflow } from 'lucide-react';
import { Button, Input, Modal, Textarea } from '@/components/ui';
import {
  AUTOMATION_ACTIONS,
  AUTOMATION_CONDITION_FIELDS,
  AUTOMATION_TRIGGERS,
  COMMON_IANA_TIMEZONES,
  detectBrowserTimezone,
  extractApiError,
  getDefaultFutureDateTime,
} from '@/constants/phase18';

function normalizeConditionForForm(cond) {
  if (!cond) return { field: 'subject_contains', value: '' };
  if (Array.isArray(cond.value)) {
    return { field: cond.field, value: cond.value.join(', ') };
  }
  return { field: cond.field, value: String(cond.value || '') };
}

function serializeConditionFromForm(row) {
  const val = (row.value || '').trim();
  if (!val) return null;
  if (
    row.field === 'followup_status_in' ||
    row.field === 'scheduled_email_status_in' ||
    row.field === 'priority_in'
  ) {
    const items = val
      .split(',')
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    return items.length ? { field: row.field, value: items } : null;
  }
  return { field: row.field, value: val };
}

/**
 * Controlled rule builder modal — strict validated schema, zero arbitrary user code.
 * Displays unsupported real-time Gmail webhook triggers honestly as disabled.
 */
export default function AutomationBuilderModal({
  open = false,
  onClose,
  onSubmit,
  initialRule = null,
  triggerCatalog = AUTOMATION_TRIGGERS,
  defaultTimezone = '',
}) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [triggerType, setTriggerType] = useState('manual_run');
  const [localDate, setLocalDate] = useState('');
  const [localTime, setLocalTime] = useState('');
  const [timezone, setTimezone] = useState('UTC');
  const [conditionLogic, setConditionLogic] = useState('AND');
  const [conditions, setConditions] = useState([]);
  const [actionType, setActionType] = useState('send_in_app_notification');
  const [maxPerDay, setMaxPerDay] = useState(20);

  // Action-specific structured fields
  const [notifTitle, setNotifTitle] = useState('Automation alert');
  const [notifMessage, setNotifMessage] = useState('Review your recent email workflow item.');
  const [delayHours, setDelayHours] = useState(48);
  const [fupPriority, setFupPriority] = useState('medium');
  const [fupPurpose, setFupPurpose] = useState('Follow up on email');
  const [snoozeHours, setSnoozeHours] = useState(24);
  const [draftSubjectPrefix, setDraftSubjectPrefix] = useState('Follow-up: ');
  const [draftBody, setDraftBody] = useState('');
  const [aiObjective, setAiObjective] = useState('professional_followup');
  const [sendTo, setSendTo] = useState('');
  const [sendSubject, setSendSubject] = useState('');
  const [sendBody, setSendBody] = useState('');
  const [delayMinutes, setDelayMinutes] = useState(15);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (!open) return;
    const def = getDefaultFutureDateTime(120);
    setName(initialRule?.name || '');
    setDescription(initialRule?.description || '');
    setTriggerType(initialRule?.trigger_type || 'manual_run');
    setLocalDate(initialRule?.trigger_config?.local_date || def.localDate);
    setLocalTime(initialRule?.trigger_config?.local_time || def.localTime);
    setTimezone(initialRule?.timezone || defaultTimezone || detectBrowserTimezone() || 'UTC');
    setConditionLogic(initialRule?.condition_logic || 'AND');
    setConditions((initialRule?.conditions || []).map(normalizeConditionForForm));
    setActionType(initialRule?.action_type || 'send_in_app_notification');
    setMaxPerDay(initialRule?.max_executions_per_day || 20);

    const cfg = initialRule?.action_config || {};
    setNotifTitle(cfg.title || 'Automation alert');
    setNotifMessage(cfg.message || 'Review your email workflow update.');
    setDelayHours(cfg.delay_hours || 48);
    setFupPriority(cfg.priority || 'medium');
    setFupPurpose(cfg.purpose || 'Follow up on email');
    setSnoozeHours(cfg.snooze_hours || 24);
    setDraftSubjectPrefix(cfg.subject_prefix || 'Follow-up: ');
    setDraftBody(cfg.body_text || '');
    setAiObjective(cfg.objective || 'professional_followup');
    setSendTo((cfg.to_emails || []).join(', '));
    setSendSubject(cfg.subject || '');
    setSendBody(cfg.body_text || '');
    setDelayMinutes(cfg.delay_minutes || 15);
    setErrorMsg('');
  }, [open, initialRule, defaultTimezone]);

  const buildActionConfig = () => {
    switch (actionType) {
      case 'send_in_app_notification':
        return {
          title: notifTitle.trim(),
          message: notifMessage.trim(),
          severity: 'info',
          action_url: '/app/automation',
        };
      case 'create_followup_reminder':
        return {
          delay_hours: Number(delayHours) || 48,
          priority: fupPriority,
          purpose: fupPurpose.trim() || 'Follow up on email',
          notes: '',
        };
      case 'snooze_followup':
        return { snooze_hours: Number(snoozeHours) || 24 };
      case 'create_compose_draft':
        return {
          subject_prefix: draftSubjectPrefix,
          body_text: draftBody,
        };
      case 'generate_ai_followup_suggestion':
        return {
          objective: aiObjective,
          tone: 'professional',
          length: 'short',
          save_as_draft: true,
        };
      case 'create_scheduled_email':
        return {
          to_emails: sendTo
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
          cc_emails: [],
          bcc_emails: [],
          subject: sendSubject.trim(),
          body_text: sendBody.trim(),
          delay_minutes: Math.max(2, Number(delayMinutes) || 15),
        };
      default:
        return {};
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    if (!name.trim()) {
      setErrorMsg('Rule name is required.');
      return;
    }
    const triggerConfig =
      triggerType === 'scheduled_datetime'
        ? { local_date: localDate, local_time: localTime }
        : {};

    const serializedConditions = conditions.map(serializeConditionFromForm).filter(Boolean);

    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        description: description.trim(),
        template_key: initialRule?.template_key || initialRule?.key || '',
        trigger_type: triggerType,
        trigger_config: triggerConfig,
        condition_logic: conditionLogic,
        conditions: serializedConditions,
        action_type: actionType,
        action_config: buildActionConfig(),
        timezone,
        max_executions_per_day: Math.max(1, Math.min(100, Number(maxPerDay) || 20)),
      });
      onClose?.();
    } catch (err) {
      setErrorMsg(extractApiError(err, 'Failed to save automation rule.').message);
    } finally {
      setSubmitting(false);
    }
  };

  const isSendCapable = actionType === 'create_scheduled_email';

  return (
    <Modal
      open={open}
      onClose={submitting ? undefined : onClose}
      title={initialRule?.id ? 'Edit Automation Rule' : 'Create Automation Rule'}
      description="Structured, allowlisted triggers and actions only. No arbitrary user code is executed."
      size="lg"
      footer={
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" size="sm" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="automation-builder-form"
            size="sm"
            loading={submitting}
            leftIcon={<Workflow className="h-3.5 w-3.5" />}
          >
            {initialRule?.id ? 'Save Rule' : 'Create Rule'}
          </Button>
        </div>
      }
    >
      <form id="automation-builder-form" onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <Input
              label="Rule Name"
              placeholder="e.g. 3-Day Post-Send Follow-up Reminder"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <Input
            label="Daily Run Limit"
            type="number"
            min={1}
            max={100}
            value={maxPerDay}
            onChange={(e) => setMaxPerDay(e.target.value)}
          />
        </div>

        <Input
          label="Description (optional)"
          placeholder="Explain what this workflow does"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />

        {/* Trigger selector — unavailable triggers shown honestly disabled */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="auto-trigger"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              Trigger
            </label>
            <select
              id="auto-trigger"
              value={triggerType}
              onChange={(e) => setTriggerType(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              {triggerCatalog.map((trig) => (
                <option key={trig.type} value={trig.type} disabled={!trig.available}>
                  {trig.label}
                  {!trig.available ? ' (Unavailable)' : ''}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="auto-tz"
              className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
            >
              IANA Timezone
            </label>
            <select
              id="auto-tz"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
            >
              {COMMON_IANA_TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </div>
        </div>

        {triggerType === 'scheduled_datetime' && (
          <div className="grid grid-cols-1 gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Trigger Date
              </label>
              <input
                type="date"
                value={localDate}
                onChange={(e) => setLocalDate(e.target.value)}
                required
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Trigger Time (24h)
              </label>
              <input
                type="time"
                value={localTime}
                onChange={(e) => setLocalTime(e.target.value)}
                required
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm"
              />
            </div>
          </div>
        )}

        {/* Conditions */}
        <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-[var(--color-text-primary)]">
                Conditions (optional)
              </span>
              <select
                aria-label="Condition logic"
                value={conditionLogic}
                onChange={(e) => setConditionLogic(e.target.value)}
                className="h-7 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs"
              >
                <option value="AND">Match ALL (AND)</option>
                <option value="OR">Match ANY (OR)</option>
              </select>
            </div>
            <Button
              type="button"
              size="xs"
              variant="outline"
              onClick={() =>
                setConditions((prev) => [...prev, { field: 'subject_contains', value: '' }])
              }
              leftIcon={<Plus className="h-3 w-3" />}
            >
              Add Condition
            </Button>
          </div>
          {conditions.length === 0 ? (
            <p className="text-xs text-[var(--color-text-muted)]">
              No filters applied — runs whenever the trigger fires.
            </p>
          ) : (
            <div className="space-y-2">
              {conditions.map((row, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <select
                    value={row.field}
                    onChange={(e) =>
                      setConditions((prev) =>
                        prev.map((c, i) => (i === idx ? { ...c, field: e.target.value } : c)),
                      )
                    }
                    className="h-8 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs"
                  >
                    {AUTOMATION_CONDITION_FIELDS.map((f) => (
                      <option key={f.value} value={f.value}>
                        {f.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="text"
                    value={row.value}
                    placeholder="e.g. proposal or high, urgent"
                    onChange={(e) =>
                      setConditions((prev) =>
                        prev.map((c, i) => (i === idx ? { ...c, value: e.target.value } : c)),
                      )
                    }
                    className="h-8 flex-1 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs"
                  />
                  <Button
                    type="button"
                    size="xs"
                    variant="ghost"
                    aria-label="Remove condition"
                    onClick={() => setConditions((prev) => prev.filter((_, i) => i !== idx))}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Action selector */}
        <div>
          <label
            htmlFor="auto-action"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            Action
          </label>
          <select
            id="auto-action"
            value={actionType}
            onChange={(e) => setActionType(e.target.value)}
            className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
          >
            {AUTOMATION_ACTIONS.map((act) => (
              <option key={act.type} value={act.type}>
                {act.label}
              </option>
            ))}
          </select>
        </div>

        {/* Action config fields */}
        <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] p-3">
          {actionType === 'send_in_app_notification' && (
            <>
              <Input
                label="Notification Title"
                value={notifTitle}
                onChange={(e) => setNotifTitle(e.target.value)}
                required
              />
              <Textarea
                label="Notification Message"
                rows={2}
                value={notifMessage}
                onChange={(e) => setNotifMessage(e.target.value)}
                required
              />
            </>
          )}

          {actionType === 'create_followup_reminder' && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Input
                label="Delay (hours)"
                type="number"
                min={1}
                max={4320}
                value={delayHours}
                onChange={(e) => setDelayHours(e.target.value)}
              />
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                  Priority
                </label>
                <select
                  value={fupPriority}
                  onChange={(e) => setFupPriority(e.target.value)}
                  className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </div>
              <Input
                label="Purpose"
                value={fupPurpose}
                onChange={(e) => setFupPurpose(e.target.value)}
              />
            </div>
          )}

          {actionType === 'snooze_followup' && (
            <Input
              label="Snooze Duration (hours)"
              type="number"
              min={1}
              max={1440}
              value={snoozeHours}
              onChange={(e) => setSnoozeHours(e.target.value)}
            />
          )}

          {actionType === 'create_compose_draft' && (
            <>
              <Input
                label="Subject Prefix"
                value={draftSubjectPrefix}
                onChange={(e) => setDraftSubjectPrefix(e.target.value)}
              />
              <Textarea
                label="Draft Body Template"
                rows={4}
                value={draftBody}
                onChange={(e) => setDraftBody(e.target.value)}
              />
            </>
          )}

          {actionType === 'generate_ai_followup_suggestion' && (
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                AI Follow-up Objective (saved as draft — never auto-sent)
              </label>
              <select
                value={aiObjective}
                onChange={(e) => setAiObjective(e.target.value)}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm"
              >
                <option value="polite_reminder">Polite Reminder</option>
                <option value="professional_followup">Professional Follow-up</option>
                <option value="meeting_followup">Meeting Follow-up</option>
                <option value="proposal_followup">Proposal Follow-up</option>
                <option value="no_response">No Response Check-in</option>
                <option value="thank_you">Thank You</option>
                <option value="custom">Custom</option>
              </select>
            </div>
          )}

          {isSendCapable && (
            <div className="space-y-3">
              <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-2.5 text-xs text-[var(--color-warning-text)]">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  Send-capable rules ALWAYS save <strong>paused and unapproved</strong>. After saving,
                  you must explicitly approve the exact recipients, subject, body, and verified Gmail
                  sender account. Any future material edit automatically revokes approval.
                </span>
              </div>
              <Input
                label="Exact Recipients (To, comma-separated)"
                placeholder="recipient@example.com"
                value={sendTo}
                onChange={(e) => setSendTo(e.target.value)}
              />
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="sm:col-span-2">
                  <Input
                    label="Exact Subject"
                    value={sendSubject}
                    onChange={(e) => setSendSubject(e.target.value)}
                  />
                </div>
                <Input
                  label="Queue Delay (min)"
                  type="number"
                  min={2}
                  max={43200}
                  value={delayMinutes}
                  onChange={(e) => setDelayMinutes(e.target.value)}
                />
              </div>
              <Textarea
                label="Exact Message Body"
                rows={4}
                value={sendBody}
                onChange={(e) => setSendBody(e.target.value)}
              />
            </div>
          )}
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
      </form>
    </Modal>
  );
}
