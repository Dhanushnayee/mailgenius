import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, FileText, FileUp, FolderOpen, Info, Mic } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useResumeAI } from '@/hooks/useResumeAI';
import PageHeader from '@/components/layout/PageHeader';
import ResumeUpload from '@/components/resume/ResumeUpload';
import ResumeList from '@/components/resume/ResumeList';
import ResumeDetails from '@/components/resume/ResumeDetails';
import { Button, Dialog, EmptyState, ErrorState, Skeleton } from '@/components/ui';

export default function ResumeAIPage({ defaultShowUpload = false, initialTab = 'analysis' }) {
  useDocumentTitle('Resume AI');
  const navigate = useNavigate();
  const { resumeId = '' } = useParams();

  const [showUpload, setShowUpload] = useState(defaultShowUpload);
  const [deleteTarget, setDeleteTarget] = useState(null);

  useEffect(() => {
    if (defaultShowUpload) {
      setShowUpload(true);
    }
  }, [defaultShowUpload]);

  const {
    resumes,
    loadingList,
    listError,
    activeResume,
    analyses,
    loadingDetail,
    detailError,
    busyAction,
    actionError,
    duplicateWarning,
    comparison,
    clearActionError,
    clearDuplicateWarning,
    loadResumes,
    uploadResume,
    parseResume,
    analyzeResume,
    matchJob,
    improveResume,
    updateResume,
    deleteResume,
    compareResumes,
    exportReport,
  } = useResumeAI(resumeId);

  const handleSelectResume = (id) => {
    navigate(`/app/resume-ai/${id}`);
  };

  const handleUploaded = (created) => {
    setShowUpload(false);
    if (created?.id) {
      navigate(`/app/resume-ai/${created.id}`);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget?.id) return;
    const deletedId = deleteTarget.id;
    try {
      await deleteResume(deletedId);
      setDeleteTarget(null);
      if (resumeId === deletedId) {
        navigate('/app/resume-ai', { replace: true });
      }
    } catch {
      setDeleteTarget(null);
    }
  };

  const safeWrap = (fn) => async (...args) => {
    try {
      return await fn(...args);
    } catch {
      return null;
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Resume AI"
        description="Upload PDF, DOCX, or TXT resumes to parse structured profiles, inspect application-generated ATS estimate scores, match job descriptions, compare versions, and export reports."
        breadcrumbs={[
          { label: 'Productivity' },
          ...(resumeId || defaultShowUpload
            ? [
                { label: 'Resume AI', to: '/app/resume-ai' },
                { label: defaultShowUpload ? 'Upload Resume' : activeResume?.title || 'Resume' },
              ]
            : [{ label: 'Resume AI' }]),
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant={showUpload ? 'outline' : 'primary'}
              size="sm"
              leftIcon={<FileUp className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={() => setShowUpload((prev) => !prev)}
            >
              {showUpload ? 'Hide Upload' : 'Upload Resume'}
            </Button>
            <Button
              to="/app/document-ai"
              variant="outline"
              size="sm"
              leftIcon={<FolderOpen className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Document AI
            </Button>
            <Button
              to="/app/voice-email"
              variant="outline"
              size="sm"
              leftIcon={<Mic className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Voice-to-Email
            </Button>
          </div>
        }
      />

      {duplicateWarning && (
        <div
          role="status"
          className="flex items-start justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
        >
          <div className="flex items-start gap-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            <p>
              {duplicateWarning.message ||
                'An identical resume file (same SHA-256 checksum) already exists in your library. The upload was still saved as requested.'}
            </p>
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={clearDuplicateWarning}>
            Dismiss
          </Button>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-3 text-xs text-[var(--color-error-text)]"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
            <p>{actionError}</p>
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={clearActionError}>
            Dismiss
          </Button>
        </div>
      )}

      {showUpload && (
        <ResumeUpload
          resumes={resumes}
          onUpload={uploadResume}
          uploading={busyAction === 'upload'}
          onUploaded={handleUploaded}
        />
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        <aside className="space-y-3 lg:col-span-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
              Your Resumes ({resumes.length})
            </h2>
          </div>
          {listError ? (
            <ErrorState
              title="Could not load resumes"
              description={listError}
              onRetry={loadResumes}
            />
          ) : (
            <ResumeList
              resumes={resumes}
              selectedId={resumeId}
              loading={loadingList}
              onSelect={handleSelectResume}
              onRequestDelete={setDeleteTarget}
            />
          )}
        </aside>

        <section className="lg:col-span-8">
          {loadingDetail ? (
            <div className="space-y-3 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
              <Skeleton className="h-6 w-56" />
              <Skeleton className="h-4 w-80" />
              <Skeleton className="h-48 w-full" />
            </div>
          ) : detailError ? (
            <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
              <ErrorState
                title="Could not open resume"
                description={detailError}
                onRetry={() => navigate('/app/resume-ai')}
                retryLabel="Back to Resume AI"
              />
            </div>
          ) : activeResume ? (
            <ResumeDetails
              key={`${activeResume.id}-${initialTab}`}
              resume={activeResume}
              allResumes={resumes}
              analyses={analyses}
              comparison={comparison}
              initialTab={initialTab}
              busyAction={busyAction}
              onRename={safeWrap((title) => updateResume(activeResume.id, { title }))}
              onSaveCorrections={safeWrap((structured_profile_corrections) =>
                updateResume(activeResume.id, { structured_profile_corrections }),
              )}
              onParse={safeWrap((forceRefresh) =>
                parseResume(activeResume.id, { forceRefresh: Boolean(forceRefresh) }),
              )}
              onAnalyze={safeWrap((opts) => analyzeResume(activeResume.id, opts))}
              onMatchJob={safeWrap((opts) => matchJob(activeResume.id, opts))}
              onImprove={safeWrap((opts) => improveResume(activeResume.id, opts))}
              onCompare={safeWrap((opts) => compareResumes(activeResume.id, opts))}
              onExport={safeWrap((opts) => exportReport(activeResume.id, opts))}
              onRequestDelete={setDeleteTarget}
            />
          ) : (
            <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-8">
              <EmptyState
                icon={FileText}
                title={resumes.length ? 'Select a resume to inspect' : 'Upload your first resume'}
                description={
                  resumes.length
                    ? 'Choose any resume from the list on the left to parse profile data, run ATS-oriented estimates, match against job descriptions, or compare versions.'
                    : 'Files are validated by magic bytes and stored privately under your account. No text or score is ever fabricated.'
                }
                action={
                  !showUpload ? (
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      leftIcon={<FileUp className="h-3.5 w-3.5" strokeWidth={1.75} />}
                      onClick={() => setShowUpload(true)}
                    >
                      Upload Resume
                    </Button>
                  ) : null
                }
              />
            </div>
          )}
        </section>
      </div>

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        intent="destructive"
        loading={busyAction === 'delete'}
        title="Delete resume permanently?"
        description={
          deleteTarget
            ? `This permanently deletes "${deleteTarget.title}", its private stored file, extracted text, and saved analysis history. This action cannot be undone.`
            : ''
        }
        confirmLabel="Delete Resume"
      />
    </div>
  );
}
