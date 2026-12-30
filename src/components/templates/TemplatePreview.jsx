import { useEffect, useState } from 'react';
import { CheckCircle2, FileText, RefreshCw, Send } from 'lucide-react';
import { substitutePlainTextPreview } from '../../constants/phase13Management';
import { previewTemplate } from '../../services/emailTemplateService';
import { Badge, Button, Modal, Spinner } from '../ui';
import TemplateVariableForm from './TemplateVariableForm';

/**
 * Interactive Template Preview & Variable Replacement Modal.
 * Uses authoritative backend rendering (HTML-escaped + sanitized) before insertion/replacement.
 */
export default function TemplatePreview({
  template,
  open,
  onClose,
  mode = 'library', // 'library' | 'compose'
  onApplyToNewDraft,
  onInsertAtCursor,
  onReplaceDraft,
}) {
  const [values, setValues] = useState({});
  const [previewData, setPreviewData] = useState(null);
  const [missingRequired, setMissingRequired] = useState([]);
  const [loading, setLoading] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open || !template) return;
    const defaults = {};
    for (const v of template.variables || []) {
      defaults[v.variable_name] = v.default_value || '';
    }
    setValues(defaults);
    setMissingRequired([]);
    setError(null);
    setPreviewData({
      rendered_subject: substitutePlainTextPreview(template.subject || '', defaults),
      rendered_body_text: substitutePlainTextPreview(template.body_text || '', defaults),
      rendered_body_html: template.body_html || '',
      missing_required: [],
      unresolved_optional: [],
    });
  }, [open, template]);

  const handleRefreshPreview = async (overrideValues = values) => {
    if (!template) return;
    setLoading(true);
    setError(null);
    try {
      const res = await previewTemplate(template.id, {
        variables: overrideValues,
        strictRequired: false,
        recordUsage: false,
      });
      setPreviewData(res?.preview || null);
      setMissingRequired(res?.preview?.missing_required || []);
    } catch (err) {
      setError(err?.message || 'Unable to generate live preview.');
    } finally {
      setLoading(false);
    }
  };

  const handleFieldChange = (varName, nextVal) => {
    const nextValues = { ...values, [varName]: nextVal };
    setValues(nextValues);
    setMissingRequired((prev) => prev.filter((item) => item !== varName));
    setPreviewData((prev) => ({
      ...(prev || {}),
      rendered_subject: substitutePlainTextPreview(template?.subject || '', nextValues),
      rendered_body_text: substitutePlainTextPreview(template?.body_text || '', nextValues),
    }));
  };

  const resolveValidatedRender = async () => {
    if (!template) return null;
    setApplying(true);
    setError(null);
    try {
      const res = await previewTemplate(template.id, {
        variables: values,
        strictRequired: true,
        recordUsage: true,
      });
      setPreviewData(res?.preview || null);
      setMissingRequired([]);
      return res?.preview;
    } catch (err) {
      const missing = err?.errors?.missing_required;
      if (Array.isArray(missing) && missing.length > 0) {
        setMissingRequired(missing);
      }
      setError(err?.message || 'Please complete all required template variables.');
      return null;
    } finally {
      setApplying(false);
    }
  };

  const handleAction = async (callback) => {
    const rendered = await resolveValidatedRender();
    if (!rendered) return;
    callback?.({
      template,
      renderedSubject: rendered.rendered_subject,
      renderedBodyHtml: rendered.rendered_body_html,
      renderedBodyText: rendered.rendered_body_text,
    });
    onClose?.();
  };

  if (!template) return null;

  const renderedSubject =
    previewData?.rendered_subject ?? substitutePlainTextPreview(template.subject || '', values);
  const renderedText =
    previewData?.rendered_body_text ?? substitutePlainTextPreview(template.body_text || '', values);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={template.name}
      description={
        template.description ||
        `Category: ${template.category_label || template.category} — fill in variables and review before applying.`
      }
      size="lg"
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">{template.category_label || template.category}</Badge>
            {(template.tags || []).map((tag) => (
              <Badge key={tag} variant="default" size="sm">
                #{tag}
              </Badge>
            ))}
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => handleRefreshPreview(values)}
            disabled={loading}
            className="gap-1.5"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Server Preview
          </Button>
        </div>

        <TemplateVariableForm
          variables={template.variables || []}
          values={values}
          missingRequired={missingRequired}
          onChange={handleFieldChange}
        />

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
          >
            {error}
          </div>
        )}

        <div className="rounded-xl border border-[var(--color-border-default)] bg-[var(--color-surface-subtle)]/50 p-4">
          <div className="flex items-center justify-between border-b border-[var(--color-border-subtle)] pb-2.5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
              <FileText className="h-3.5 w-3.5" />
              <span>Rendered Email Preview</span>
            </div>
            {loading && <Spinner size="sm" />}
          </div>

          <div className="mt-3 space-y-2.5">
            <div>
              <span className="text-xs font-medium text-[var(--color-text-muted)]">Subject: </span>
              <span className="text-sm font-semibold text-[var(--color-text-primary)]">
                {renderedSubject || '(No subject)'}
              </span>
            </div>

            <div className="max-h-64 overflow-y-auto whitespace-pre-wrap rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-elevated)] p-3.5 text-sm leading-relaxed text-[var(--color-text-primary)]">
              {renderedText || '(Empty body)'}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-[var(--color-border-subtle)] pt-3">
          <Button variant="ghost" onClick={onClose} disabled={applying}>
            Close
          </Button>

          {mode === 'compose' ? (
            <>
              <Button
                variant="outline"
                disabled={applying}
                onClick={() => handleAction(onInsertAtCursor)}
              >
                Insert at Cursor
              </Button>
              <Button
                variant="primary"
                disabled={applying}
                onClick={() => handleAction(onReplaceDraft)}
                className="gap-1.5"
              >
                <CheckCircle2 className="h-4 w-4" />
                Replace Email Content
              </Button>
            </>
          ) : (
            <Button
              variant="primary"
              disabled={applying}
              onClick={() => handleAction(onApplyToNewDraft)}
              className="gap-1.5"
            >
              <Send className="h-4 w-4" />
              Use in Compose
            </Button>
          )}
        </div>
      </div>
    </Modal>
  );
}
