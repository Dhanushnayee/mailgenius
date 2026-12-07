import { useEffect, useState } from 'react';
import { Eye, LayoutTemplate } from 'lucide-react';
import { listTemplates } from '../../services/emailTemplateService';
import { Badge, Button, EmptyState, Input, Modal, Spinner } from '../ui';
import TemplatePreview from '../templates/TemplatePreview';

/**
 * In-Compose Template Browser + Preview/Variable Replacement Modal.
 * Supports both Insert at Cursor and Replace Email Content cleanly.
 */
export default function ComposeTemplatePickerModal({
  open,
  onClose,
  onInsertAtCursor,
  onReplaceDraft,
}) {
  const [query, setQuery] = useState('');
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedTemplate, setSelectedTemplate] = useState(null);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await listTemplates(
          { q: query || undefined, is_archived: 'false', page_size: 20 },
          { signal: controller.signal }
        );
        setTemplates(data?.items || []);
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setError(err?.message || 'Unable to load templates.');
      } finally {
        setLoading(false);
      }
    }, query ? 200 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [open, query]);

  return (
    <>
      <Modal
        open={open && !selectedTemplate}
        onClose={onClose}
        title="Use Email Template"
        description="Select a saved template to fill variables, preview, and insert or replace your email draft."
        size="lg"
      >
        <div className="space-y-4">
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onClear={() => setQuery('')}
            placeholder="Search your templates..."
            aria-label="Search templates to insert"
          />

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </p>
          )}

          {loading ? (
            <div className="flex items-center justify-center py-10">
              <Spinner />
            </div>
          ) : templates.length === 0 ? (
            <EmptyState
              title="No templates available"
              description="Create a template from the Templates page or use 'Save as Template' right from Compose."
            />
          ) : (
            <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
              {templates.map((tpl) => (
                <div
                  key={tpl.id}
                  className="flex flex-col gap-2 rounded-xl border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] p-3.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <LayoutTemplate className="h-3.5 w-3.5 text-[var(--color-brand-primary)]" />
                      <span className="truncate text-sm font-semibold text-[var(--color-text-primary)]">
                        {tpl.name}
                      </span>
                      <Badge variant="secondary" size="sm">
                        {tpl.category_label || tpl.category}
                      </Badge>
                      {(tpl.variables?.length || 0) > 0 && (
                        <Badge variant="info" size="sm">
                          {tpl.variables.length} vars
                        </Badge>
                      )}
                    </div>
                    <p className="mt-1 truncate text-xs text-[var(--color-text-secondary)]">
                      {tpl.subject || tpl.snippet || 'No subject'}
                    </p>
                  </div>

                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => setSelectedTemplate(tpl)}
                    className="shrink-0 gap-1"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview & Apply
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>
      </Modal>

      <TemplatePreview
        template={selectedTemplate}
        open={Boolean(selectedTemplate)}
        onClose={() => setSelectedTemplate(null)}
        mode="compose"
        onInsertAtCursor={(payload) => {
          onInsertAtCursor?.(payload);
          setSelectedTemplate(null);
          onClose?.();
        }}
        onReplaceDraft={(payload) => {
          onReplaceDraft?.(payload);
          setSelectedTemplate(null);
          onClose?.();
        }}
      />
    </>
  );
}
