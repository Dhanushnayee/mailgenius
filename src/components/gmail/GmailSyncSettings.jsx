import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  Pause,
  Play,
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Checkbox,
  Select,
} from '@/components/ui';
import {
  GMAIL_SYNC_MAX_MESSAGES_OPTIONS,
  GMAIL_SYNC_SCOPE_PRESETS,
  GMAIL_SYNC_UI_STATES,
  GMAIL_SYNC_WINDOW_OPTIONS,
  formatGmailTimestamp,
} from '@/constants/gmailInbox';
import GmailSyncProgress from './GmailSyncProgress';

const RUN_STATUS_VARIANTS = {
  completed: 'success',
  running: 'info',
  queued: 'info',
  paused: 'warning',
  failed: 'error',
  partial_failed: 'warning',
};

/**
 * Full Gmail Synchronization Settings & History panel:
 * selective sync configuration, start/refresh/pause/resume controls,
 * privacy/retention disclosures, disconnect link, and recent sync run history table.
 */
export default function GmailSyncSettings({
  status,
  history = [],
  labels = [],
  actionLoading = false,
  onStartSync,
  onRefreshSync,
  onPauseSync,
  onResumeSync,
}) {
  const cfg = status?.sync_config || {};
  const [scopePreset, setScopePreset] = useState(cfg.scope_preset || 'inbox_only');
  const [selectedLabelIds, setSelectedLabelIds] = useState(cfg.selected_label_ids || ['INBOX']);
  const [recentDays, setRecentDays] = useState(String(cfg.recent_days || 30));
  const [maxMessages, setMaxMessages] = useState(String(cfg.max_messages || 100));
  const [includeDrafts, setIncludeDrafts] = useState(
    cfg.include_drafts !== undefined ? Boolean(cfg.include_drafts) : true,
  );
  const [includeSpamTrash, setIncludeSpamTrash] = useState(Boolean(cfg.include_spam_trash));

  useEffect(() => {
    if (!status?.sync_config) return;
    setScopePreset(status.sync_config.scope_preset || 'inbox_only');
    setSelectedLabelIds(status.sync_config.selected_label_ids || ['INBOX']);
    setRecentDays(String(status.sync_config.recent_days || 30));
    setMaxMessages(String(status.sync_config.max_messages || 100));
    setIncludeDrafts(
      status.sync_config.include_drafts !== undefined
        ? Boolean(status.sync_config.include_drafts)
        : true,
    );
    setIncludeSpamTrash(Boolean(status.sync_config.include_spam_trash));
  }, [status?.sync_config]);

  const toggleLabelSelection = (labelId) => {
    setSelectedLabelIds((prev) =>
      prev.includes(labelId) ? prev.filter((id) => id !== labelId) : [...prev, labelId],
    );
  };

  const handleSaveAndStartSync = () => {
    onStartSync?.({
      scope_preset: scopePreset,
      selected_label_ids: scopePreset === 'selected_labels' ? selectedLabelIds : [],
      recent_days: Number(recentDays),
      max_messages: Number(maxMessages),
      include_drafts: includeDrafts,
      include_spam_trash: includeSpamTrash,
    });
  };

  const uiState = status?.ui_state || 'not_connected';
  const stateMeta = GMAIL_SYNC_UI_STATES[uiState] || GMAIL_SYNC_UI_STATES.not_connected;
  const counts = status?.counts || {};
  const isPaused = uiState === 'paused' || status?.automatic_sync_enabled === false;

  return (
    <div className="space-y-5">
      {/* Status overview */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>Gmail Synchronization Status</CardTitle>
              <CardDescription>
                Connected mailbox: {status?.gmail_email_address || status?.google_email || '—'}
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={stateMeta.variant}>{stateMeta.label}</Badge>
              <Badge variant="neutral" icon={<ShieldCheck className="h-3 w-3" />}>
                Read-Only Scope
              </Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <GmailSyncProgress status={status} />

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
              <p className="text-xs text-[var(--color-text-muted)]">Synced Messages</p>
              <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                {counts.messages ?? 0}
              </p>
            </div>
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
              <p className="text-xs text-[var(--color-text-muted)]">Synced Threads</p>
              <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                {counts.threads ?? 0}
              </p>
            </div>
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
              <p className="text-xs text-[var(--color-text-muted)]">Synced Labels</p>
              <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                {counts.labels ?? 0}
              </p>
            </div>
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3">
              <p className="text-xs text-[var(--color-text-muted)]">Read-Only Gmail Drafts</p>
              <p className="mt-1 text-xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                {counts.drafts ?? 0}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--color-text-secondary)]">
            <span className="inline-flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-[var(--color-text-muted)]" />
              Last completed: {formatGmailTimestamp(status?.last_sync_completed_at)}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--color-text-muted)]" />
              Last incremental sync: {formatGmailTimestamp(status?.last_incremental_sync_at)}
            </span>
          </div>

          {status?.last_error_message && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-3 text-xs text-[var(--color-error-text)]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Last Synchronization Error</p>
                <p className="mt-0.5">{status.last_error_message}</p>
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1">
            {status?.initial_sync_completed && (
              <Button
                variant="primary"
                size="sm"
                loading={actionLoading}
                disabled={Boolean(status?.is_syncing)}
                onClick={() => onRefreshSync?.()}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              >
                Refresh Incremental Sync
              </Button>
            )}
            {!isPaused ? (
              <Button
                variant="outline"
                size="sm"
                disabled={actionLoading}
                onClick={() => onPauseSync?.()}
                leftIcon={<Pause className="h-3.5 w-3.5" />}
              >
                Pause Automatic Sync
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                disabled={actionLoading}
                onClick={() => onResumeSync?.()}
                leftIcon={<Play className="h-3.5 w-3.5" />}
              >
                Resume Automatic Sync
              </Button>
            )}
            <Link
              to="/app/settings/connected-accounts"
              className="ml-auto text-xs font-medium text-[var(--color-error-text)] hover:underline"
            >
              Disconnect Google / Gmail Account
            </Link>
          </div>
        </CardContent>
      </Card>

      {/* Selective sync configuration */}
      <Card>
        <CardHeader>
          <CardTitle>Selective Synchronization Scope</CardTitle>
          <CardDescription>
            Control which labels, time range, and message cap are synchronized into MailGenius AI.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <Select
              label="Scope Preset"
              value={scopePreset}
              onChange={(e) => setScopePreset(e.target.value)}
              options={GMAIL_SYNC_SCOPE_PRESETS.map((p) => ({ value: p.value, label: p.label }))}
            />
            <Select
              label="Recent Time Window"
              value={recentDays}
              onChange={(e) => setRecentDays(e.target.value)}
              options={GMAIL_SYNC_WINDOW_OPTIONS.map((o) => ({
                value: String(o.value),
                label: o.label,
              }))}
            />
            <Select
              label="Message Cap"
              value={maxMessages}
              onChange={(e) => setMaxMessages(e.target.value)}
              options={GMAIL_SYNC_MAX_MESSAGES_OPTIONS.map((o) => ({
                value: String(o.value),
                label: o.label,
              }))}
            />
          </div>

          {scopePreset === 'selected_labels' && (
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 space-y-2">
              <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                Choose Gmail Labels to Synchronize
              </p>
              {labels.length === 0 ? (
                <p className="text-xs text-[var(--color-text-muted)]">
                  Run an initial sync first to populate your custom Gmail labels. INBOX will be used by default.
                </p>
              ) : (
                <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
                  {labels.map((lbl) => (
                    <Checkbox
                      key={lbl.gmail_label_id}
                      label={lbl.name}
                      checked={selectedLabelIds.includes(lbl.gmail_label_id)}
                      onChange={() => toggleLabelSelection(lbl.gmail_label_id)}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="space-y-2">
            <Checkbox
              label="Synchronize read-only Gmail drafts"
              description="Stores Gmail drafts in a separate read-only view without modifying internal MailGenius drafts."
              checked={includeDrafts}
              onChange={(e) => setIncludeDrafts(e.target.checked)}
            />
            <Checkbox
              label="Include Spam and Trash"
              description="Disabled by default to minimize synced mailbox storage."
              checked={includeSpamTrash}
              onChange={(e) => setIncludeSpamTrash(e.target.checked)}
            />
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <strong>Data retention & disconnect policy:</strong> Disconnecting your Google account
            immediately revokes OAuth access, stops future Gmail synchronization, and leaves all
            internal MailGenius AI drafts, templates, and AI history completely intact.
          </div>

          <Button
            variant="primary"
            size="sm"
            loading={actionLoading}
            disabled={Boolean(status?.is_syncing)}
            onClick={handleSaveAndStartSync}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            {status?.initial_sync_completed
              ? 'Save Scope & Run Sync'
              : 'Start Initial Synchronization'}
          </Button>
        </CardContent>
      </Card>

      {/* Sync Run History */}
      <Card>
        <CardHeader>
          <CardTitle>Synchronization History</CardTitle>
          <CardDescription>Recent synchronization runs and error diagnostics.</CardDescription>
        </CardHeader>
        <CardContent>
          {history.length === 0 ? (
            <p className="text-xs text-[var(--color-text-muted)]">
              No synchronization runs have been recorded yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--color-border)] text-[var(--color-text-muted)]">
                    <th className="py-2 pr-3 font-medium">Type</th>
                    <th className="py-2 pr-3 font-medium">Status</th>
                    <th className="py-2 pr-3 font-medium">Messages</th>
                    <th className="py-2 pr-3 font-medium">Drafts</th>
                    <th className="py-2 pr-3 font-medium">Started</th>
                    <th className="py-2 font-medium">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {history.map((run) => (
                    <tr key={run.id}>
                      <td className="py-2 pr-3 font-medium capitalize text-[var(--color-text-primary)]">
                        {String(run.run_type || '').replace(/_/g, ' ')}
                      </td>
                      <td className="py-2 pr-3">
                        <Badge variant={RUN_STATUS_VARIANTS[run.status] || 'neutral'}>
                          {String(run.status || '').replace(/_/g, ' ')}
                        </Badge>
                      </td>
                      <td className="font-code py-2 pr-3 tabular-nums text-[var(--color-text-secondary)]">
                        {run.messages_upserted ?? 0}
                      </td>
                      <td className="font-code py-2 pr-3 tabular-nums text-[var(--color-text-secondary)]">
                        {run.drafts_synced ?? 0}
                      </td>
                      <td className="py-2 pr-3 text-[var(--color-text-muted)]">
                        {formatGmailTimestamp(run.started_at)}
                      </td>
                      <td className="py-2 text-[var(--color-text-secondary)]">
                        {run.error_message ||
                          (run.failed_items_count > 0
                            ? `${run.failed_items_count} item(s) could not be fetched`
                            : '—')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
