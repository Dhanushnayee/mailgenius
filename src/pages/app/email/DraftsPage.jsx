import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageHeader from '@/components/layout/PageHeader';
import EmailSubNav from '@/components/email/EmailSubNav';
import EmailWorkspace from '@/components/email/EmailWorkspace';

/**
 * Full Email Workspace & Local Draft Management route (/app/email/drafts).
 */
export default function DraftsPage() {
  useDocumentTitle('Drafts — Email Workspace');

  return (
    <div className="space-y-5">
      <PageHeader
        title="Email Drafts"
        description="Search, organize, preview, edit, and manage your local MailGenius AI email drafts and attachments."
        breadcrumbs={[{ label: 'Email Workspace' }, { label: 'Drafts' }]}
      />

      <EmailSubNav activeSection="drafts" />

      <EmailWorkspace initialMode="list" />
    </div>
  );
}
