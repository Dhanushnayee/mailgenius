import { useState } from 'react';
import { Search, X } from 'lucide-react';
import { Button, Input } from '@/components/ui';

export default function DocumentSearch({ filters, onChangeFilters }) {
  const [draftQuery, setDraftQuery] = useState(filters.q || '');

  const handleSubmit = (e) => {
    e.preventDefault();
    onChangeFilters({ q: draftQuery });
  };

  const handleReset = () => {
    setDraftQuery('');
    onChangeFilters({ q: '', documentType: 'all', status: 'all' });
  };

  const hasActive = Boolean(filters.q || filters.documentType !== 'all' || filters.status !== 'all');

  return (
    <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2">
      <div className="relative min-w-[200px] flex-1">
        <Input
          value={draftQuery}
          onChange={(e) => setDraftQuery(e.target.value)}
          placeholder="Search filename, title, or extracted text..."
          aria-label="Search uploaded documents"
        />
      </div>
      <select
        aria-label="Filter by file type"
        value={filters.documentType}
        onChange={(e) => onChangeFilters({ documentType: e.target.value })}
        className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs text-[var(--color-text)]"
      >
        <option value="all">All types</option>
        <option value="pdf">PDF</option>
        <option value="docx">DOCX</option>
        <option value="txt">TXT</option>
        <option value="csv">CSV</option>
        <option value="xlsx">XLSX</option>
      </select>
      <select
        aria-label="Filter by extraction status"
        value={filters.status}
        onChange={(e) => onChangeFilters({ status: e.target.value })}
        className="h-9 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-xs text-[var(--color-text)]"
      >
        <option value="all">All statuses</option>
        <option value="completed">Ready</option>
        <option value="ocr_required">OCR Required</option>
        <option value="password_protected">Password Protected</option>
        <option value="failed">Failed</option>
      </select>
      <Button type="submit" variant="outline" size="sm" leftIcon={<Search className="h-3.5 w-3.5" />}>
        Search
      </Button>
      {hasActive && (
        <Button type="button" variant="ghost" size="sm" onClick={handleReset} leftIcon={<X className="h-3.5 w-3.5" />}>
          Reset
        </Button>
      )}
    </form>
  );
}
