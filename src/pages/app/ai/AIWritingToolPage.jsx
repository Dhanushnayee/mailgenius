import { useNavigate } from 'react-router-dom';
import { Activity, PenSquare, Sparkles } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageHeader from '@/components/layout/PageHeader';
import { Badge, Button, Card, CardContent } from '@/components/ui';
import AIWritingWorkspace from '@/components/ai/AIWritingWorkspace';
import { WRITING_TOOL_MAP } from '@/constants/writingTools';
import { useToast } from '@/hooks/useToast';

/**
 * Dedicated Phase 11 AI Writing Improvement page powering:
 * - /app/ai/rewrite
 * - /app/ai/grammar
 * - /app/ai/tone
 * - /app/ai/shorten
 * - /app/ai/expand
 * - /app/ai/improve
 */
export default function AIWritingToolPage({ tool = 'rewrite' }) {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const toolMeta = WRITING_TOOL_MAP[tool] || WRITING_TOOL_MAP.rewrite;

  useDocumentTitle(toolMeta.label);

  const handleToolChange = (nextTool) => {
    const target = WRITING_TOOL_MAP[nextTool];
    if (target?.route && target.route !== toolMeta.route) {
      navigate(target.route);
    }
  };

  const handleOpenInCompose = (result) => {
    if (!result?.improved_html) return;
    showToast({
      title: 'Opened in Compose Email',
      description: 'Review your improved email body, add your subject line, and save your draft.',
      variant: 'success',
      duration: 2400,
    });
    navigate('/app/email/compose', {
      state: {
        generatedBodyHtml: result.improved_html,
        generatedBodyText: result.improved_text,
      },
    });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={toolMeta.label}
        description={toolMeta.description}
        breadcrumbs={[
          { label: 'Dashboard', to: '/app/dashboard' },
          { label: 'AI Tools' },
          { label: toolMeta.label },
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
          <AIWritingWorkspace
            initialTool={toolMeta.id}
            onToolChange={handleToolChange}
            mode="standalone"
            onOpenInCompose={handleOpenInCompose}
          />
        </CardContent>
      </Card>
    </div>
  );
}
