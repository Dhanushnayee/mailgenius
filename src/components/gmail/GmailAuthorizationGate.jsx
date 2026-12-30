import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Lock,
  Mail,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Checkbox, Select } from '@/components/ui';
import {
  GMAIL_READONLY_SCOPE,
  GMAIL_SYNC_MAX_MESSAGES_OPTIONS,
  GMAIL_SYNC_SCOPE_PRESETS,
  GMAIL_SYNC_WINDOW_OPTIONS,
} from '@/constants/gmailInbox';

/**
 * Handles all pre-inbox Gmail onboarding and authorization gates honestly:
 * 1. not_connected -> prompt to connect Google account via Phase 14 OAuth
 * 2. permission_required -> explain incremental read-only Gmail consent before requesting gmail.readonly
 * 3. reauthorization_required -> clear warning + reconnect button
 * 4. not_synchronized -> selective initial synchronization controls + privacy notice
 */
export default function GmailAuthorizationGate({
  status,
  actionLoading = false,
  onConnectGoogle,
  onAuthorizeGmail,
  onStartSync,
  returnTarget = 'inbox',
}) {
  const uiState = status?.ui_state || 'not_connected';
  const [scopePreset, setScopePreset] = useState(status?.sync_config?.scope_preset || 'inbox_only');
  const [recentDays, setRecentDays] = useState(String(status?.sync_config?.recent_days || 30));
  const [maxMessages, setMaxMessages] = useState(String(status?.sync_config?.max_messages || 100));
  const [includeDrafts, setIncludeDrafts] = useState(
    status?.sync_config?.include_drafts !== undefined ? Boolean(status.sync_config.include_drafts) : true,
  );
  const [includeSpamTrash, setIncludeSpamTrash] = useState(
    Boolean(status?.sync_config?.include_spam_trash),
  );

  if (uiState === 'not_connected') {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <div className="flex items-center gap-2">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-[var(--radius-lg)] bg-[var(--color-primary-soft)] text-[var(--color-primary)]">
              <Mail className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <CardTitle>Connect Your Google Account First</CardTitle>
              <CardDescription>
                Link your Google account via secure OAuth 2.0 before enabling read-only Gmail inbox access.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <p className="font-semibold text-[var(--color-text-primary)]">
              Two-step, least-privilege authorization
            </p>
            <p className="mt-1">
              MailGenius AI never assumes mailbox access automatically. First connect your Google identity,
              then explicitly grant read-only Gmail access when you are ready to synchronize your inbox.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              loading={actionLoading}
              onClick={() => onConnectGoogle?.({ returnTarget })}
            >
              Connect Google Account
            </Button>
            <Link
              to="/app/settings/connected-accounts"
              className="text-xs font-medium text-[var(--color-primary)] hover:underline"
            >
              Manage Connected Accounts
            </Link>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (uiState === 'permission_required') {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-[var(--radius-lg)] bg-[var(--color-warning-soft)] text-[var(--color-warning-text)]">
                <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <CardTitle>Authorize Read-Only Gmail Access</CardTitle>
                <CardDescription>
                  Connected as {status?.google_email || 'your Google account'}. Additional Gmail permission is required.
                </CardDescription>
              </div>
            </div>
            <Badge variant="warning">Incremental Consent</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <p className="font-semibold text-[var(--color-text-primary)]">
              Requested Permission Scope
            </p>
            <p className="font-code rounded bg-[var(--color-surface)] px-2 py-1 text-[11px] text-[var(--color-text-primary)] border border-[var(--color-border)]">
              {GMAIL_READONLY_SCOPE}
            </p>
            <ul className="mt-2 space-y-1.5">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-success-text)]" />
                <span>Read synchronized Gmail messages, threads, labels, and drafts inside MailGenius AI.</span>
              </li>
              <li className="flex items-start gap-2">
                <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-primary)]" />
                <span>
                  <strong>Strictly read-only:</strong> MailGenius AI cannot send emails, reply, delete messages,
                  modify labels, or edit your Gmail drafts.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-primary)]" />
                <span>
                  If you cancel consent, your existing Google account identity connection remains intact.
                </span>
              </li>
            </ul>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              loading={actionLoading}
              onClick={() => onAuthorizeGmail?.({ returnTarget })}
            >
              Authorize Read-Only Gmail Access
            </Button>
            <Link
              to="/app/settings/connected-accounts"
              className="text-xs font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:underline"
            >
              Review Connected Account Settings
            </Link>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (uiState === 'reauthorization_required') {
    return (
      <Card className="mx-auto max-w-2xl border-[var(--color-error-border)]">
        <CardHeader>
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-[var(--radius-lg)] bg-[var(--color-error-soft)] text-[var(--color-error-text)]">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <CardTitle>Gmail Reauthorization Required</CardTitle>
              <CardDescription>
                Your Google OAuth token or Gmail permission expired or was revoked.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
            {status?.last_error_message ||
              'Please reauthorize read-only Gmail access to resume reading and synchronizing your inbox. Your internal MailGenius AI drafts and templates remain untouched.'}
          </p>
          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              loading={actionLoading}
              onClick={() => onAuthorizeGmail?.({ returnTarget })}
            >
              Reauthorize Gmail Access
            </Button>
            <Link
              to="/app/settings/connected-accounts"
              className="text-xs font-medium text-[var(--color-text-secondary)] hover:underline"
            >
              Connected Accounts
            </Link>
          </div>
        </CardContent>
      </Card>
    );
  }

  // uiState === 'not_synchronized'
  const handleStart = () => {
    onStartSync?.({
      scope_preset: scopePreset,
      recent_days: Number(recentDays),
      max_messages: Number(maxMessages),
      include_drafts: includeDrafts,
      include_spam_trash: includeSpamTrash,
    });
  };

  return (
    <Card className="mx-auto max-w-2xl">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle>Start Read-Only Gmail Synchronization</CardTitle>
            <CardDescription>
              Choose a selective scope for your initial sync of {status?.gmail_email_address || status?.google_email}.
            </CardDescription>
          </div>
          <Badge variant="info">Selective Sync</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Synchronization Scope"
            value={scopePreset}
            onChange={(e) => setScopePreset(e.target.value)}
            options={GMAIL_SYNC_SCOPE_PRESETS.filter((p) => p.value !== 'selected_labels').map(
              (preset) => ({
                value: preset.value,
                label: preset.label,
              }),
            )}
          />
          <Select
            label="Recent Time Window"
            value={recentDays}
            onChange={(e) => setRecentDays(e.target.value)}
            options={GMAIL_SYNC_WINDOW_OPTIONS.map((opt) => ({
              value: String(opt.value),
              label: opt.label,
            }))}
          />
          <Select
            label="Initial Message Limit"
            value={maxMessages}
            onChange={(e) => setMaxMessages(e.target.value)}
            options={GMAIL_SYNC_MAX_MESSAGES_OPTIONS.map((opt) => ({
              value: String(opt.value),
              label: opt.label,
            }))}
          />
        </div>

        <div className="space-y-2 pt-1">
          <Checkbox
            label="Include read-only Gmail drafts"
            description="Synchronizes Gmail drafts into a separate read-only view without modifying MailGenius AI drafts."
            checked={includeDrafts}
            onChange={(e) => setIncludeDrafts(e.target.checked)}
          />
          <Checkbox
            label="Include Spam and Trash messages"
            description="Off by default to keep your workspace focused and minimize stored mailbox data."
            checked={includeSpamTrash}
            onChange={(e) => setIncludeSpamTrash(e.target.checked)}
          />
        </div>

        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]">
          <strong>Privacy notice:</strong> Only your selected Gmail scope is synchronized and sanitized
          server-side. Remote tracking images are blocked by default. You can pause sync or disconnect
          at any time.
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="primary"
            loading={actionLoading}
            onClick={handleStart}
            leftIcon={<RefreshCw className="h-4 w-4" />}
          >
            Start Gmail Synchronization
          </Button>
          <Link
            to="/app/inbox/sync"
            className="text-xs font-medium text-[var(--color-primary)] hover:underline"
          >
            Advanced Sync Settings
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
