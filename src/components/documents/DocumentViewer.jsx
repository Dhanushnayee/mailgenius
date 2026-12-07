import { useState } from 'react';
import { Trash2 } from 'lucide-react';
import { formatBytes, formatRelativeDate } from '@/constants/phase17';
import { Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui';
import DocumentProcessingStatus from './DocumentProcessingStatus';
import DocumentSummary from './DocumentSummary';
import DocumentChat from './DocumentChat';
import DocumentExtractionPanel from './DocumentExtractionPanel';
import DocumentComparison from './DocumentComparison';

const TABS = [
  { id: 'summary', label: 'Summarize' },
  { id: 'chat', label: 'Grounded Q&A' },
  { id: 'extract', label: 'Extract Data' },
  { id: 'compare', label: 'Compare' },
  { id: 'text', label: 'Extracted Text' },
];

export default function DocumentViewer({
  document,
  allDocuments = [],
  interactions = [],
  comparisonResult = null,
  initialTab = 'summary',
  busyAction = '',
  onRefreshStatus,
  onSummarize,
  onAsk,
  onExtract,
  onCompare,
  onRequestDelete,
}) {
  const [activeTab, setActiveTab] = useState(initialTab);

  if (!document) return null;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>{document.title}</CardTitle>
            <p className="mt-1 text-xs text-[var(--color-text-muted)]">
              {document.original_filename} · {document.document_type?.toUpperCase()} ·{' '}
              {formatBytes(document.file_size)} · Uploaded {formatRelativeDate(document.uploaded_at)}
              {document.retention_expires_at
                ? ` · Auto-expires ${formatRelativeDate(document.retention_expires_at)}`
                : ''}
            </p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() => onRequestDelete(document)}
          >
            Delete
          </Button>
        </CardHeader>
        <CardContent className="pt-0">
          <DocumentProcessingStatus document={document} onRefresh={onRefreshStatus} />
        </CardContent>
      </Card>

      <div
        role="tablist"
        aria-label="Document AI tools"
        className="flex flex-wrap gap-1 border-b border-[var(--color-border)] pb-2"
      >
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`rounded-[var(--radius-md)] px-3 py-1.5 text-xs font-medium transition-colors ${
              activeTab === tab.id
                ? 'bg-[var(--color-primary)] text-[var(--color-primary-foreground)]'
                : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)]'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'summary' && (
        <DocumentSummary
          document={document}
          interactions={interactions}
          onSummarize={onSummarize}
          busy={busyAction === 'summarize'}
        />
      )}
      {activeTab === 'chat' && (
        <DocumentChat
          document={document}
          interactions={interactions}
          onAsk={onAsk}
          busy={busyAction === 'ask'}
        />
      )}
      {activeTab === 'extract' && (
        <DocumentExtractionPanel
          document={document}
          interactions={interactions}
          onExtract={onExtract}
          busy={busyAction === 'extract'}
        />
      )}
      {activeTab === 'compare' && (
        <DocumentComparison
          documents={allDocuments}
          primaryDocumentId={document.id}
          comparisonResult={comparisonResult}
          onCompare={onCompare}
          busy={busyAction === 'compare'}
        />
      )}
      {activeTab === 'text' && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Extracted Plain Text</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="max-h-[480px] overflow-auto whitespace-pre-wrap rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 font-mono text-xs text-[var(--color-text-secondary)]">
              {document.extracted_text || 'No selectable text was extracted from this document.'}
            </pre>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
