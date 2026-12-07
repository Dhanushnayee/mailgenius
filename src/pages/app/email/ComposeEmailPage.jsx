import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { FileText, Mic } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { emailService } from '@/services/emailService';
import PageHeader from '@/components/layout/PageHeader';
import EmailSubNav from '@/components/email/EmailSubNav';
import ComposeEmail from '@/components/email/ComposeEmail';
import { Button, ErrorState, Skeleton } from '@/components/ui';

/**
 * Dedicated Compose Email workspace route (/app/email/compose).
 * Supports reopening an existing local draft via ?draft=<uuid> or receiving
 * a reviewed AI-generated email body handoff from /app/ai/generate.
 */
export default function ComposeEmailPage() {
  useDocumentTitle('Compose Email');
  const location = useLocation();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedDraftId = searchParams.get('draft') || '';
  const oauthStatusParam = searchParams.get('oauth_status') || '';
  const oauthErrorParam = searchParams.get('oauth_error') || '';
  const templateHandoff = !requestedDraftId ? location.state?.templateDraft || null : null;
  const handoffBodyHtml = !requestedDraftId
    ? templateHandoff?.bodyHtml || location.state?.generatedBodyHtml || ''
    : '';
  const handoffBodyText = !requestedDraftId ? location.state?.generatedBodyText || '' : '';
  const handoffSubject = !requestedDraftId
    ? templateHandoff?.subject || location.state?.generatedSubject || ''
    : '';
  const handoffTemplateId = templateHandoff?.templateId || null;

  const [loadedDraft, setLoadedDraft] = useState(null);
  const [loadingDraft, setLoadingDraft] = useState(Boolean(requestedDraftId));
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    if (!requestedDraftId) {
      setLoadedDraft(null);
      setLoadingDraft(false);
      setLoadError('');
      return undefined;
    }

    let active = true;
    setLoadingDraft(true);
    setLoadError('');

    emailService
      .getDraft(requestedDraftId)
      .then((res) => {
        if (!active) return;
        setLoadedDraft(res?.data?.draft || null);
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load the requested email draft.');
      })
      .finally(() => {
        if (active) setLoadingDraft(false);
      });

    return () => {
      active = false;
    };
  }, [requestedDraftId]);

  const handleClearOAuthParams = useCallback(() => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.delete('oauth_status');
        next.delete('oauth_error');
        return next;
      },
      { replace: true },
    );
  }, [setSearchParams]);

  const handleDraftSaved = (savedDraft) => {
    if (savedDraft?.id && savedDraft.id !== requestedDraftId) {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.set('draft', savedDraft.id);
          return next;
        },
        { replace: true },
      );
    }
  };

  const handleDraftDeleted = () => {
    setLoadedDraft(null);
    setSearchParams({}, { replace: true });
  };

  const handleComposeNew = () => {
    setLoadedDraft(null);
    setSearchParams({}, { replace: true });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Compose Email"
        description="Draft rich-text emails with recipient chips, formatting controls, validated attachments, local draft autosave, and confirmed Gmail sending."
        breadcrumbs={[{ label: 'Email Workspace' }, { label: 'Compose Email' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              to="/app/voice-email"
              variant="outline"
              size="sm"
              leftIcon={<Mic className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Voice Dictate
            </Button>
            <Button
              to="/app/email/drafts"
              variant="outline"
              size="sm"
              leftIcon={<FileText className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              All Drafts
            </Button>
          </div>
        }
      />

      <EmailSubNav activeSection="compose" />

      {loadingDraft ? (
        <div className="space-y-3 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-52 w-full" />
        </div>
      ) : loadError ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <ErrorState
            title="Could not open draft"
            description={loadError}
            onRetry={() => navigate('/app/email/drafts')}
            retryLabel="Back to Drafts"
          />
        </div>
      ) : (
        <ComposeEmail
          key={
            loadedDraft?.id ||
            (handoffTemplateId
              ? `compose-template-${handoffTemplateId}`
              : handoffBodyHtml || handoffSubject
                ? 'compose-ai-handoff'
                : 'compose-new')
          }
          initialDraft={loadedDraft}
          initialSubject={handoffSubject}
          initialBodyHtml={handoffBodyHtml}
          initialBodyText={handoffBodyText}
          initialSourceTemplateId={handoffTemplateId}
          oauthStatusParam={oauthStatusParam}
          oauthErrorParam={oauthErrorParam}
          onClearOAuthParams={handleClearOAuthParams}
          onViewSentHistory={() => navigate('/app/email/sent')}
          onComposeNew={handleComposeNew}
          onDraftSaved={handleDraftSaved}
          onDraftDeleted={handleDraftDeleted}
          onClose={() => navigate('/app/email/drafts')}
        />
      )}
    </div>
  );
}
