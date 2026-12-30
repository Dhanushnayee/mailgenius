import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Pause,
  Play,
  RefreshCw,
  Settings2,
  ShieldCheck,
} from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import { GMAIL_SYNC_UI_STATES, formatGmailTimestamp } from '@/constants/gmailInbox';
import GmailSyncProgress from './GmailSyncProgress';

/**
 * Compact header/status bar showing current Gmail synchronization state, last sync timestamp,
 * read-only indicator, and safe sync controls (Refresh, Pause/Resume, Sync Settings).
 */
export default function GmailSyncStatus({
  status,
  actionLoading = false,
  onRefreshSync = null,
  onPauseSync = null,
  onResumeSync = null,
  onReauthorize = null,
  compact = false,
}) {
  if (!status) return null;

  const uiState = status.ui_state || 'not_connected';
  const meta = GMAIL_SYNC_UI_STATES[uiState] || GMAIL_SYNC_UI_STATES.not_connected;
  const counts = status.counts || {};
  const isPaused = uiState === 'paused' || status.automatic_sync_enabled === false;
  const isAuthorized = Boolean(status.gmail_authorized && !status.requires_reauthorization);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2.5 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3.5 py-2.5">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <Badge variant={meta.variant}>
            {uiState === 'completed' && (
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            )}
            {(uiState === 'failed' || uiState === 'reauthorization_required') && (
              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
            )}
            {meta.label}
          </Badge>

          <Badge variant="neutral" icon={<ShieldCheck className="h-3 w-3" />}>
            Read-Only Gmail
          </Badge>

          {status.gmail_email_address && (
            <span className="truncate text-xs font-medium text-[var(--color-text-secondary)]">
              {status.gmail_email_address}
            </span>
          )}

          {!compact && status.last_sync_completed_at && (
            <span className="text-xs text-[var(--color-text-muted)]">
              Last synced {formatGmailTimestamp(status.last_sync_completed_at)}
            </span>
          )}

          {!compact && status.initial_sync_completed && (
            <span className="text-xs text-[var(--color-text-muted)] tabular-nums">
              · {counts.messages ?? 0} messages · {counts.threads ?? 0} threads · {counts.drafts ?? 0} drafts
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {uiState === 'reauthorization_required' && onReauthorize && (
            <Button
              size="sm"
              variant="primary"
              loading={actionLoading}
              onClick={() => onReauthorize()}
            >
              Reauthorize Gmail
            </Button>
          )}

          {isAuthorized && status.initial_sync_completed && onRefreshSync && (
            <Button
              size="sm"
              variant="outline"
              disabled={actionLoading || status.is_syncing}
              onClick={() => onRefreshSync()}
              leftIcon={
                <RefreshCw
                  className={status.is_syncing ? 'h-3.5 w-3.5 animate-spin' : 'h-3.5 w-3.5'}
                />
              }
            >
              Refresh Sync
            </Button>
          )}

          {isAuthorized && status.initial_sync_completed && !isPaused && onPauseSync && (
            <Button
              size="sm"
              variant="ghost"
              disabled={actionLoading}
              onClick={() => onPauseSync()}
              leftIcon={<Pause className="h-3.5 w-3.5" />}
            >
              Pause
            </Button>
          )}

          {isAuthorized && isPaused && onResumeSync && (
            <Button
              size="sm"
              variant="outline"
              disabled={actionLoading}
              onClick={() => onResumeSync()}
              leftIcon={<Play className="h-3.5 w-3.5" />}
            >
              Resume
            </Button>
          )}

          <Link
            to="/app/inbox/sync"
            className="inline-flex h-8 items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs font-medium text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
          >
            <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Sync Settings</span>
          </Link>
        </div>
      </div>

      <GmailSyncProgress status={status} />

      {uiState === 'failed' && status.last_error_message && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-3.5 py-2.5 text-xs text-[var(--color-error-text)]"
        >
          <span>
            <strong>Synchronization error:</strong> {status.last_error_message}
          </span>
          {onRefreshSync && (
            <Button size="sm" variant="outline" onClick={() => onRefreshSync()}>
              Retry Sync
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
