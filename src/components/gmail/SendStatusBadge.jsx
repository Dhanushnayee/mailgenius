import { AlertTriangle, CheckCircle2, Clock, Loader2, XCircle } from 'lucide-react';
import { Badge } from '@/components/ui';
import { SEND_STATUS_META } from '@/constants/gmailSend';

/**
 * Displays honest Gmail send lifecycle status.
 * Strictly avoids false "Delivered", "Opened", or "Read by recipient" claims.
 */
export default function SendStatusBadge({ status = 'draft', showIcon = true, className = '' }) {
  const meta = SEND_STATUS_META[status] || {
    label: status || 'Unknown',
    variant: 'neutral',
    description: '',
  };

  let Icon = Clock;
  let iconClass = 'h-3 w-3 shrink-0';
  if (status === 'sent') {
    Icon = CheckCircle2;
  } else if (status === 'failed') {
    Icon = XCircle;
  } else if (status === 'unknown' || status === 'pending_confirmation') {
    Icon = AlertTriangle;
  } else if (status === 'sending') {
    Icon = Loader2;
    iconClass = 'h-3 w-3 shrink-0 animate-spin';
  }

  return (
    <Badge
      variant={meta.variant}
      title={meta.description}
      className={className}
      data-testid={`send-status-badge-${status}`}
    >
      {showIcon && <Icon className={iconClass} strokeWidth={2} aria-hidden="true" />}
      <span>{meta.label}</span>
    </Badge>
  );
}
