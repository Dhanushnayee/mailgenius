import { ArrowLeft, Edit3 } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import EmailSubNav from '@/components/email/EmailSubNav';
import { Button } from '@/components/ui';
import VersionHistory from '@/components/versions/VersionHistory';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

export default function DraftVersionsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  useDocumentTitle('Draft Version History');

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/app/email/history')}
            className="mb-1.5 -ml-2 gap-1.5"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Email History
          </Button>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            Draft Versions & Comparison
          </h1>
          <p className="mt-0.5 text-sm text-[var(--color-text-secondary)]">
            Compare revisions side-by-side, save checkpoints, or non-destructively restore any version.
          </p>
        </div>

        {id && (
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigate(`/app/email/compose?draft=${id}`)}
            className="gap-1.5"
          >
            <Edit3 className="h-4 w-4" />
            Open in Compose
          </Button>
        )}
      </div>

      <EmailSubNav activeSection="history" />

      <VersionHistory draftId={id} />
    </div>
  );
}
