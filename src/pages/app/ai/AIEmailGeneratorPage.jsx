import { useNavigate } from 'react-router-dom';
import { Activity, PenSquare, Sparkles } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageHeader from '@/components/layout/PageHeader';
import { Badge, Button, Card, CardContent } from '@/components/ui';
import EmailGeneratorPanel from '@/components/ai/EmailGeneratorPanel';
import { useToast } from '@/hooks/useToast';

/**
 * Phase 10 dedicated AI Email Generator page at /app/ai/generate.
 * Connects to the real server-side Gemini AI engine and hands off reviewed
 * body content cleanly to Compose Email without overwriting subjects.
 */
export default function AIEmailGeneratorPage() {
  useDocumentTitle('AI Email Generator');
  const navigate = useNavigate();
  const { showToast } = useToast();

  const handleOpenInCompose = (variation) => {
    if (!variation?.body_html) return;
    showToast({
      title: 'Opened in Compose Email',
      description: 'Review, edit, add your subject line, and save your draft.',
      variant: 'success',
      duration: 2400,
    });
    navigate('/app/email/compose', {
      state: {
        generatedBodyHtml: variation.body_html,
        generatedBodyText: variation.body_text,
      },
    });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Email Generator"
        description="Generate personalized, ready-to-edit email bodies powered by server-side Gemini AI across professional, academic, career, personal, and customer scenarios."
        breadcrumbs={[
          { label: 'Dashboard', to: '/app/dashboard' },
          { label: 'AI Tools' },
          { label: 'AI Email Generator' },
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="success" icon={<Sparkles className="h-3 w-3" />}>
              Gemini Powered
            </Badge>
            <Button
              to="/app/ai/status"
              variant="outline"
              size="sm"
              leftIcon={<Activity className="h-3.5 w-3.5" />}
            >
              AI Engine Status
            </Button>
            <Button
              to="/app/email/compose"
              variant="outline"
              size="sm"
              leftIcon={<PenSquare className="h-3.5 w-3.5" />}
            >
              Compose Email
            </Button>
          </div>
        }
      />

      <Card>
        <CardContent className="p-4 sm:p-6">
          <EmailGeneratorPanel
            mode="standalone"
            onOpenInCompose={handleOpenInCompose}
          />
        </CardContent>
      </Card>
    </div>
  );
}
