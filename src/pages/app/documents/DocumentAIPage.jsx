import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  FileText,
  FileUp,
  FolderOpen,
  GitCompare,
  Info,
  Mic,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useDocumentAI } from '@/hooks/useDocumentAI';
import PageHeader from '@/components/layout/PageHeader';
import DocumentUpload from '@/components/documents/DocumentUpload';
import DocumentSearch from '@/components/documents/DocumentSearch';
import DocumentList from '@/components/documents/DocumentList';
import DocumentViewer from '@/components/documents/DocumentViewer';
import DocumentComparison from '@/components/documents/DocumentComparison';
import { Button, Dialog, EmptyState, ErrorState, Skeleton } from '@/components/ui';

export default function DocumentAIPage({ initialTab = 'summary' }) {
  useDocumentTitle('Document AI');
  const navigate = useNavigate();
  const { documentId = '' } = useParams();

  const [showUpload, setShowUpload] = useState(false);
  const [showStandaloneCompare, setShowStandaloneCompare] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const {
    documents,
    totalCount,
    page,
    hasNext,
    filters,
    loadingList,
    listError,
    activeDocument,
    interactions,
    loadingDetail,
    detailError,
    busyAction,
    actionError,
    duplicateWarning,
    comparisonResult,
    setPage,
    updateFilters,
    clearActionError,
    clearDuplicateWarning,
    loadDocuments,
    uploadDocument,
    summarizeDocument,
    askQuestion,
    extractStructured,
    compareDocuments,
    deleteDocument,
    refreshStatus,
  } = useDocumentAI(documentId);

  const readyDocumentsCount = documents.filter((d) => d.processing_status === 'completed').length;

  const handleSelectDocument = (id) => {
    setShowStandaloneCompare(false);
    navigate(`/app/document-ai/${id}`);
  };

  const handleUploaded = (created) => {
    setShowUpload(false);
    if (created?.id) {
      navigate(`/app/document-ai/${created.id}`);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget?.id) return;
    const deletedId = deleteTarget.id;
    try {
      await deleteDocument(deletedId);
      setDeleteTarget(null);
      if (documentId === deletedId) {
        navigate('/app/document-ai', { replace: true });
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
        title="Document AI"
        description="Upload PDF, DOCX, TXT, CSV, or XLSX files for private text extraction, multi-style summaries, grounded Q&A with citations, structured data extraction, and two-document comparisons."
        breadcrumbs={[
          { label: 'Productivity' },
          ...(documentId
            ? [
                { label: 'Document AI', to: '/app/document-ai' },
                { label: activeDocument?.title || 'Document Viewer' },
              ]
            : [{ label: 'Document AI' }]),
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
              {showUpload ? 'Hide Upload' : 'Upload Document'}
            </Button>
            {readyDocumentsCount >= 2 && (
              <Button
                type="button"
                variant={showStandaloneCompare ? 'primary' : 'outline'}
                size="sm"
                leftIcon={<GitCompare className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => setShowStandaloneCompare((prev) => !prev)}
              >
                Compare Two
              </Button>
            )}
            <Button
              to="/app/resume-ai"
              variant="outline"
              size="sm"
              leftIcon={<FileText className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Resume AI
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
                'A document with the same SHA-256 checksum already exists in your library.'}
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
        <DocumentUpload
          onUpload={uploadDocument}
          uploading={busyAction === 'upload'}
          onUploaded={handleUploaded}
        />
      )}

      {showStandaloneCompare && (
        <DocumentComparison
          documents={documents}
          primaryDocumentId={activeDocument?.id || ''}
          comparisonResult={comparisonResult}
          onCompare={safeWrap(compareDocuments)}
          busy={busyAction === 'compare'}
        />
      )}

      <DocumentSearch filters={filters} onChangeFilters={updateFilters} />

      <div className="grid gap-5 lg:grid-cols-12">
        <aside className="space-y-3 lg:col-span-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
              Document Library ({totalCount})
            </h2>
          </div>
          {listError ? (
            <ErrorState
              title="Could not load documents"
              description={listError}
              onRetry={() => loadDocuments()}
            />
          ) : (
            <DocumentList
              documents={documents}
              selectedId={documentId}
              loading={loadingList}
              page={page}
              hasNext={hasNext}
              totalCount={totalCount}
              onSelect={handleSelectDocument}
              onRequestDelete={setDeleteTarget}
              onPageChange={setPage}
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
                title="Could not open document"
                description={detailError}
                onRetry={() => navigate('/app/document-ai')}
                retryLabel="Back to Document AI"
              />
            </div>
          ) : activeDocument ? (
            <DocumentViewer
              key={`${activeDocument.id}-${initialTab}`}
              document={activeDocument}
              allDocuments={documents}
              interactions={interactions}
              comparisonResult={comparisonResult}
              initialTab={initialTab}
              busyAction={busyAction}
              onRefreshStatus={() => refreshStatus(activeDocument.id)}
              onSummarize={safeWrap((opts) => summarizeDocument(activeDocument.id, opts))}
              onAsk={safeWrap((question) => askQuestion(activeDocument.id, question))}
              onExtract={safeWrap((opts) => extractStructured(activeDocument.id, opts))}
              onCompare={safeWrap(compareDocuments)}
              onRequestDelete={setDeleteTarget}
            />
          ) : (
            <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-8">
              <EmptyState
                icon={FolderOpen}
                title={documents.length ? 'Select a document to inspect' : 'Upload your first document'}
                description={
                  documents.length
                    ? 'Choose any file on the left to summarize it, ask grounded questions with chunk citations, extract structured fields, or compare with another document.'
                    : 'Supports PDF, DOCX, TXT, CSV, and XLSX. Scanned image-only PDFs are flagged honestly as OCR required without fabricating text.'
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
                      Upload Document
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
        title="Delete document permanently?"
        description={
          deleteTarget
            ? `This permanently deletes "${deleteTarget.title}", its private stored file, extracted text chunks, and AI interaction records. This action cannot be undone.`
            : ''
        }
        confirmLabel="Delete Document"
      />
    </div>
  );
}
