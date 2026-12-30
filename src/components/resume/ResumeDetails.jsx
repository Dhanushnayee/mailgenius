import { useState } from 'react';
import { AlertTriangle, Check, Edit3, Trash2, X } from 'lucide-react';
import {
  formatBytes,
  formatRelativeDate,
  getStatusBadgeVariant,
  getStatusLabel,
} from '@/constants/phase17';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input } from '@/components/ui';
import ResumeProfile from './ResumeProfile';
import ResumeAnalysisDashboard from './ResumeAnalysisDashboard';
import JobDescriptionMatcher from './JobDescriptionMatcher';
import ResumeComparison from './ResumeComparison';
import ResumeVersionHistory from './ResumeVersionHistory';

const TABS = [
  { id: 'analysis', label: 'Analysis & Scores' },
  { id: 'profile', label: 'Structured Profile' },
  { id: 'match', label: 'Job Match' },
  { id: 'compare', label: 'Compare' },
  { id: 'history', label: 'History' },
  { id: 'text', label: 'Extracted Text' },
];

export default function ResumeDetails({
  resume,
  allResumes = [],
  analyses = [],
  comparison = null,
  initialTab = 'analysis',
  busyAction = '',
  onRename,
  onSaveCorrections,
  onParse,
  onAnalyze,
  onMatchJob,
  onImprove,
  onCompare,
  onExport,
  onRequestDelete,
}) {
  const [activeTab, setActiveTab] = useState(initialTab);
  const [renaming, setRenaming] = useState(false);
  const [newTitle, setNewTitle] = useState(resume?.title || '');

  if (!resume) return null;

  const handleRenameSubmit = async () => {
    if (!newTitle.trim()) return;
    await onRename(newTitle.trim());
    setRenaming(false);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            {renaming ? (
              <div className="flex items-center gap-2">
                <Input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="max-w-sm"
                  aria-label="New resume title"
                />
                <Button type="button" size="sm" variant="primary" onClick={handleRenameSubmit}>
                  <Check className="h-3.5 w-3.5" />
                </Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => setRenaming(false)}>
                  <X className="h-3.5 w-3.5" />
                </Button>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle>{resume.title}</CardTitle>
                <span className="text-xs text-[var(--color-text-muted)]">v{resume.version_number}</span>
                <Badge variant={getStatusBadgeVariant(resume.processing_status)}>
                  {getStatusLabel(resume.processing_status)}
                </Badge>
              </div>
            )}
            <p className="mt-1 text-xs text-[var(--color-text-muted)]">
              {resume.original_filename} · {formatBytes(resume.file_size)} · {resume.page_count} page(s) ·{' '}
              {(resume.extracted_text_length || 0).toLocaleString()} chars · Uploaded{' '}
              {formatRelativeDate(resume.uploaded_at)}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {!renaming && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                leftIcon={<Edit3 className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => {
                  setNewTitle(resume.title);
                  setRenaming(true);
                }}
              >
                Rename
              </Button>
            )}
            <Button
              type="button"
              variant="ghost"
              size="sm"
              leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={() => onRequestDelete(resume)}
            >
              Delete
            </Button>
          </div>
        </CardHeader>

        {resume.safe_error_message && (
          <CardContent className="pt-0">
            <div
              role="alert"
              className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
              <span>{resume.safe_error_message}</span>
            </div>
          </CardContent>
        )}
      </Card>

      <div
        role="tablist"
        aria-label="Resume AI views"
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

      {activeTab === 'analysis' && (
        <ResumeAnalysisDashboard
          resume={resume}
          analyses={analyses}
          onAnalyze={onAnalyze}
          onImprove={onImprove}
          onExport={onExport}
          busyAction={busyAction}
        />
      )}
      {activeTab === 'profile' && (
        <ResumeProfile
          resume={resume}
          onParse={onParse}
          onSaveCorrections={onSaveCorrections}
          busyAction={busyAction}
        />
      )}
      {activeTab === 'match' && (
        <JobDescriptionMatcher
          resume={resume}
          analyses={analyses}
          onMatchJob={onMatchJob}
          busyAction={busyAction}
        />
      )}
      {activeTab === 'compare' && (
        <ResumeComparison
          resume={resume}
          allResumes={allResumes}
          comparison={comparison}
          onCompare={onCompare}
          busy={busyAction === 'compare'}
        />
      )}
      {activeTab === 'history' && (
        <ResumeVersionHistory analyses={analyses} onExport={onExport} />
      )}
      {activeTab === 'text' && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Extracted Plain Text</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="max-h-[480px] overflow-auto whitespace-pre-wrap rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 font-mono text-xs text-[var(--color-text-secondary)]">
              {resume.extracted_text || 'No selectable text was extracted from this file.'}
            </pre>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
