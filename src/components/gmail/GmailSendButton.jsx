import { Send } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Primary Gmail Send button inside the existing Compose editor.
 * Always routes through validation + explicit preview/confirmation (never sends directly).
 */
export default function GmailSendButton({
  onClick,
  loading = false,
  disabled = false,
  label = 'Send',
  size = 'sm',
  className = '',
}) {
  return (
    <Button
      type="button"
      size={size}
      variant="primary"
      loading={loading}
      disabled={disabled || loading}
      onClick={onClick}
      className={className}
      leftIcon={<Send className="h-3.5 w-3.5" strokeWidth={1.75} />}
      data-testid="compose-send-button"
    >
      {loading ? 'Preparing...' : label}
    </Button>
  );
}
