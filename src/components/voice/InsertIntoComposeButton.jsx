import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Hands off a reviewed Voice-to-Email draft into the existing ComposeEmail editor.
 * NEVER auto-sends; sending always requires explicit Phase 16 confirmation in Compose.
 */
export default function InsertIntoComposeButton({ draft, disabled = false }) {
  const navigate = useNavigate();

  const handleInsert = () => {
    if (!draft?.body_text) return;
    navigate('/app/email/compose', {
      state: {
        generatedSubject: draft.subject || '',
        generatedBodyHtml: draft.body_html || '',
        generatedBodyText: draft.body_text || '',
        source: 'voice_to_email',
      },
    });
  };

  return (
    <Button
      type="button"
      variant="primary"
      size="sm"
      disabled={disabled || !draft?.body_text}
      rightIcon={<ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />}
      onClick={handleInsert}
    >
      Insert into Compose (Review Before Sending)
    </Button>
  );
}
