import { useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import TemplateForm from '@/components/templates/TemplateForm';
import { Button, ErrorState, Skeleton } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import {
  createTemplate,
  getTemplate,
  updateTemplate,
} from '@/services/emailTemplateService';

export default function TemplateEditorPage() {
  const { id } = useParams();
  const isEditing = Boolean(id);
  useDocumentTitle(isEditing ? 'Edit Email Template' : 'Create Email Template');

  const navigate = useNavigate();
  const { showToast } = useToast();

  const [initialValues, setInitialValues] = useState(null);
  const [loading, setLoading] = useState(isEditing);
  const [loadError, setLoadError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isEditing) {
      setInitialValues(null);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    setLoadError(null);
    getTemplate(id, { signal: controller.signal })
      .then((tpl) => {
        setInitialValues(tpl);
      })
      .catch((err) => {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setLoadError(err?.message || 'Unable to load template.');
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [id, isEditing]);

  const handleSubmit = async (payload) => {
    setSubmitting(true);
    try {
      if (isEditing) {
        await updateTemplate(id, payload);
        showToast({
          title: 'Template updated',
          description: `"${payload.name}" has been updated.`,
          variant: 'success',
        });
      } else {
        await createTemplate(payload);
        showToast({
          title: 'Template created',
          description: `"${payload.name}" is now available in your template library.`,
          variant: 'success',
        });
      }
      navigate('/app/templates');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/app/templates')}
            className="mb-1.5 -ml-2 gap-1.5"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Templates
          </Button>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            {isEditing ? 'Edit Email Template' : 'Create Email Template'}
          </h1>
          <p className="mt-0.5 text-sm text-[var(--color-text-secondary)]">
            Configure subject, rich-text body, category, tags, and dynamic {'{{variables}}'}.
          </p>
        </div>
      </div>

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-14 w-full rounded-xl" />
          <Skeleton className="h-80 w-full rounded-xl" />
        </div>
      ) : loadError ? (
        <ErrorState
          title="Could not load template"
          description={loadError}
          onRetry={() => navigate('/app/templates')}
          retryLabel="Back to Templates"
        />
      ) : (
        <TemplateForm
          key={initialValues?.id || 'create'}
          initialValues={initialValues}
          submitting={submitting}
          submitLabel={isEditing ? 'Save Changes' : 'Create Template'}
          onSubmit={handleSubmit}
          onCancel={() => navigate('/app/templates')}
        />
      )}
    </div>
  );
}
