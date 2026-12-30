import { useState } from 'react';
import {
  AlertTriangle,
  BellRing,
  CalendarClock,
  CheckCircle2,
  Edit3,
  History,
  Pause,
  Play,
  Plus,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Workflow,
  Zap,
} from 'lucide-react';
import PageHeader from '@/components/layout/PageHeader';
import AutomationBuilderModal from '@/components/automation/AutomationBuilderModal';
import AutomationExecutionHistory from '@/components/automation/AutomationExecutionHistory';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Checkbox,
  Dialog,
  EmptyState,
  Modal,
} from '@/components/ui';
import { useAutomations } from '@/hooks/useAutomations';
import { useUserProfile } from '@/hooks/useUserProfile';
import automationService from '@/services/automationService';
import {
  AUTOMATION_STATUS_META,
  AUTOMATION_TRIGGERS,
  extractApiError,
} from '@/constants/phase18';

/**
 * Module C — Controlled Email Automation Workspace (/app/automation & /app/automations).
 */
export default function AutomationsPage() {
  const { profile, preferences } = useUserProfile();
  const activeTimezone = profile?.timezone || preferences?.timezone || 'UTC';
  const {
    filters,
    setFilters,
    items,
    counts,
    templates,
    capabilities,
    loading,
    actionLoadingId,
    error,
    setError,
    createRule,
    updateRule,
    deleteRule,
    pauseRule,
    resumeRule,
    approveSend,
    runManually,
  } = useAutomations();

  const [builderOpen, setBuilderOpen] = useState(false);
  const [editingRule, setEditingRule] = useState(null);
  const [approveTarget, setApproveTarget] = useState(null);
  const [approveConfirmed, setApproveConfirmed] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [historyRule, setHistoryRule] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [banner, setBanner] = useState('');

  const triggerCatalog = capabilities?.triggers || AUTOMATION_TRIGGERS;

  const openHistory = async (rule) => {
    setHistoryRule(rule);
    setHistoryLoading(true);
    try {
      const res = await automationService.getExecutions(rule.id);
      setExecutions(res?.items || []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load execution history.').message);
    } finally {
      setHistoryLoading(false);
    }
  };

  const handleAction = async (fn, msg) => {
    setError('');
    try {
      await fn();
      setBanner(msg);
    } catch (err) {
      setError(extractApiError(err, 'Automation action failed.').message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automation"
        description="Build safe, schema-validated email productivity rules. No starter template enables automatic sending silently."
        breadcrumbs={[{ label: 'Productivity' }, { label: 'Automation' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              to="/app/email/scheduled"
              variant="outline"
              size="sm"
              leftIcon={<CalendarClock className="h-3.5 w-3.5" />}
            >
              Scheduled Emails
            </Button>
            <Button
              to="/app/follow-ups"
              variant="outline"
              size="sm"
              leftIcon={<BellRing className="h-3.5 w-3.5" />}
            >
              Follow-ups
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setEditingRule(null);
                setBuilderOpen(true);
              }}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
            >
              New Rule
            </Button>
          </div>
        }
      />

      {/* Metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Total Rules</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)]">
              {counts.all || 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Active</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-success-text)]">
              {counts.active || 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Paused</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-text-secondary)]">
              {counts.paused || 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3.5">
            <p className="text-xs text-[var(--color-text-muted)]">Awaiting Send Approval</p>
            <p className="mt-1 text-xl font-semibold text-[var(--color-warning-text)]">
              {counts.needs_approval || 0}
            </p>
          </CardContent>
        </Card>
      </div>

      {banner && (
        <div
          role="status"
          className="flex items-center justify-between rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-3.5 py-2 text-xs text-[var(--color-success-text)]"
        >
          <span>{banner}</span>
          <button type="button" onClick={() => setBanner('')} className="underline">
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3.5 py-2 text-xs text-[var(--color-error-text)]"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Search & Status filter */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-3.5">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[var(--color-text-muted)]" />
            <input
              type="search"
              aria-label="Search automations"
              placeholder="Search automation rules..."
              value={filters.search}
              onChange={(e) => setFilters((prev) => ({ ...prev, search: e.target.value }))}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] pl-8 pr-3 text-sm text-[var(--color-text-primary)]"
            />
          </div>
          <select
            aria-label="Filter automations by status"
            value={filters.status}
            onChange={(e) => setFilters((prev) => ({ ...prev, status: e.target.value }))}
            className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)]"
          >
            <option value="all">All statuses</option>
            <option value="active">Active</option>
            <option value="paused">Paused</option>
            <option value="needs_approval">Needs Send Approval</option>
          </select>
        </CardContent>
      </Card>

      {/* Existing rules list */}
      {loading ? (
        <Card>
          <CardContent className="p-6 text-center text-sm text-[var(--color-text-muted)]">
            Loading automation rules...
          </CardContent>
        </Card>
      ) : !items.length ? (
        <EmptyState
          icon={Workflow}
          title="No automation rules created yet"
          description="Create a custom rule or pick an editable starter template below. Rules that queue scheduled emails require explicit approval before running."
          action={
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setEditingRule(null);
                setBuilderOpen(true);
              }}
            >
              Create First Rule
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {items.map((rule) => {
            const meta = AUTOMATION_STATUS_META[rule.status] || {
              label: rule.status,
              variant: 'neutral',
            };
            const busy = actionLoadingId === rule.id;
            return (
              <Card key={rule.id}>
                <CardContent className="space-y-3 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                          {rule.name}
                        </h2>
                        <Badge variant={meta.variant}>{meta.label}</Badge>
                        {rule.requires_send_approval && rule.explicit_send_authorized && (
                          <Badge variant="success" icon={<ShieldCheck className="h-3 w-3" />}>
                            Send Approved
                          </Badge>
                        )}
                      </div>
                      {rule.description && (
                        <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                          {rule.description}
                        </p>
                      )}
                      <p className="mt-1.5 text-[11px] text-[var(--color-text-muted)]">
                        Trigger: <strong>{rule.trigger_type}</strong> · Action:{' '}
                        <strong>{rule.action_type}</strong> · Runs: {rule.total_executions || 0}{' '}
                        (cap {rule.max_executions_per_day}/day)
                      </p>
                    </div>
                  </div>

                  {rule.requires_send_approval && !rule.explicit_send_authorized && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3 py-2 text-xs text-[var(--color-warning-text)]">
                      <span className="flex items-start gap-2">
                        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                        {rule.approval_revoked_reason ||
                          'Explicit review and send approval is required before this rule can queue scheduled emails.'}
                      </span>
                      <Button
                        type="button"
                        size="xs"
                        variant="outline"
                        onClick={() => {
                          setApproveTarget(rule);
                          setApproveConfirmed(false);
                        }}
                      >
                        Review & Approve Sending
                      </Button>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2 border-t border-[var(--color-border)] pt-2.5">
                    {rule.status === 'active' ? (
                      <Button
                        type="button"
                        size="xs"
                        variant="outline"
                        disabled={busy}
                        onClick={() =>
                          handleAction(() => pauseRule(rule.id), `Paused "${rule.name}".`)
                        }
                        leftIcon={<Pause className="h-3 w-3" />}
                      >
                        Pause
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        size="xs"
                        variant="outline"
                        disabled={busy || (rule.requires_send_approval && !rule.explicit_send_authorized)}
                        onClick={() =>
                          handleAction(() => resumeRule(rule.id), `Resumed "${rule.name}".`)
                        }
                        leftIcon={<Play className="h-3 w-3" />}
                      >
                        Resume
                      </Button>
                    )}
                    <Button
                      type="button"
                      size="xs"
                      variant="outline"
                      disabled={busy}
                      onClick={() =>
                        handleAction(async () => {
                          const ex = await runManually(rule.id);
                          setBanner(
                            `Manual run recorded (${ex?.status || 'done'}): ${ex?.safe_message || ''}`,
                          );
                        }, `Manual run triggered for "${rule.name}".`)
                      }
                      leftIcon={<Zap className="h-3 w-3" />}
                    >
                      Run Now
                    </Button>
                    <Button
                      type="button"
                      size="xs"
                      variant="ghost"
                      onClick={() => openHistory(rule)}
                      leftIcon={<History className="h-3 w-3" />}
                    >
                      Executions
                    </Button>
                    <Button
                      type="button"
                      size="xs"
                      variant="ghost"
                      onClick={() => {
                        setEditingRule(rule);
                        setBuilderOpen(true);
                      }}
                      leftIcon={<Edit3 className="h-3 w-3" />}
                    >
                      Edit
                    </Button>
                    <Button
                      type="button"
                      size="xs"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => setDeleteTarget(rule)}
                      leftIcon={<Trash2 className="h-3 w-3" />}
                    >
                      Delete
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Starter editable templates */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Starter Automation Templates</CardTitle>
          <CardDescription>
            Editable workflow recipes. None of these templates silently enable automatic email
            sending.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {templates.map((tpl) => (
            <div
              key={tpl.key}
              className="flex flex-col justify-between rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-xs font-semibold text-[var(--color-text-primary)]">
                    {tpl.name}
                  </h3>
                  {tpl.requires_send_approval && (
                    <Badge variant="warning">Approval Needed</Badge>
                  )}
                </div>
                <p className="mt-1.5 text-xs text-[var(--color-text-secondary)]">
                  {tpl.description}
                </p>
              </div>
              <div className="mt-3 pt-2">
                <Button
                  type="button"
                  size="xs"
                  variant="outline"
                  onClick={() => {
                    setEditingRule({ ...tpl, id: null, template_key: tpl.key });
                    setBuilderOpen(true);
                  }}
                >
                  Use Template
                </Button>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Honest trigger capability notice */}
      <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-2.5 text-xs text-[var(--color-text-secondary)]">
        <strong className="text-[var(--color-text-primary)]">Trigger availability note: </strong>
        Real-time Gmail incoming email webhooks (Pub/Sub push) are not configured in this phase.
        Use <em>Gmail Sync Completed</em> to trigger rules after a Phase 15 sync completes.
      </div>

      {/* Builder Modal */}
      <AutomationBuilderModal
        open={builderOpen}
        onClose={() => {
          setBuilderOpen(false);
          setEditingRule(null);
        }}
        initialRule={editingRule}
        triggerCatalog={triggerCatalog}
        defaultTimezone={activeTimezone}
        onSubmit={async (payload) => {
          if (editingRule?.id) {
            const updated = await updateRule(editingRule.id, payload);
            if (updated?.approval_revoked_reason) {
              setBanner('Rule saved. Material sending details changed — prior approval was revoked and rule paused.');
            } else {
              setBanner('Automation rule updated.');
            }
          } else {
            await createRule(payload);
            setBanner('Automation rule created.');
          }
        }}
      />

      {/* Explicit Send Approval Modal */}
      <Modal
        open={Boolean(approveTarget)}
        onClose={() => setApproveTarget(null)}
        title="Approve Automated Scheduled Sending"
        description="A SHA-256 snapshot hash locks these exact sending details. Any future material edit automatically revokes this approval and pauses the rule."
        footer={
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setApproveTarget(null)}>
              Cancel
            </Button>
            <Button
              type="button"
              size="sm"
              disabled={!approveConfirmed}
              onClick={() =>
                handleAction(async () => {
                  await approveSend(approveTarget.id, { confirmed: true });
                  setApproveTarget(null);
                }, 'Automation sending approved and locked to reviewed snapshot.')
              }
              leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
            >
              Approve Sending
            </Button>
          </div>
        }
      >
        {approveTarget && (
          <div className="space-y-3 text-xs">
            <div className="space-y-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
              <p>
                <strong>Rule:</strong> {approveTarget.name}
              </p>
              <p>
                <strong>Trigger:</strong> {approveTarget.trigger_type}
              </p>
              <p>
                <strong>To:</strong>{' '}
                {(approveTarget.action_config?.to_emails || []).join(', ') || 'None specified'}
              </p>
              <p>
                <strong>Subject:</strong> {approveTarget.action_config?.subject || '(Empty)'}
              </p>
              <p>
                <strong>Queue Delay:</strong> {approveTarget.action_config?.delay_minutes || 15}{' '}
                minutes after trigger
              </p>
              <div className="mt-2 whitespace-pre-wrap rounded border border-[var(--color-border)] bg-[var(--color-surface)] p-2">
                {approveTarget.action_config?.body_text || '(Empty body)'}
              </div>
            </div>
            <Checkbox
              id="confirm-automation-send-approval"
              checked={approveConfirmed}
              onChange={(e) => setApproveConfirmed(e.target.checked)}
              label="I have reviewed the exact recipients, subject, body, trigger, and delay above, and explicitly authorize this rule to queue scheduled emails via my verified Gmail account."
            />
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={async () => {
          if (!deleteTarget) return;
          const name = deleteTarget.name;
          await handleAction(() => deleteRule(deleteTarget.id), `Deleted rule "${name}".`);
          setDeleteTarget(null);
        }}
        title="Delete automation rule?"
        description={
          deleteTarget
            ? `This permanently deletes "${deleteTarget.name}" and its execution history.`
            : ''
        }
        confirmLabel="Delete rule"
        cancelLabel="Keep rule"
        intent="destructive"
      />

      {/* Execution History Modal */}
      <AutomationExecutionHistory
        open={Boolean(historyRule)}
        onClose={() => setHistoryRule(null)}
        automationName={historyRule?.name || ''}
        executions={executions}
        loading={historyLoading}
      />
    </div>
  );
}
