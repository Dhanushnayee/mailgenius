import { AlertTriangle, CheckCircle2, CircleOff, RefreshCw, ShieldAlert } from 'lucide-react';
import { GOOGLE_CONNECTION_STATUS_META } from '@/constants/googleIntegration';
import { Badge } from '@/components/ui';

const STATUS_ICONS = {
  connected: CheckCircle2,
  disconnected: CircleOff,
  expired: RefreshCw,
  revoked: ShieldAlert,
  reauthorization_required: AlertTriangle,
  error: AlertTriangle,
};

/**
 * Accessible status pill indicating the current Google OAuth connection state.
 */
export default function GoogleConnectionStatus({ status = 'disconnected', size = 'sm' }) {
  const normalized = GOOGLE_CONNECTION_STATUS_META[status] ? status : 'disconnected';
  const meta = GOOGLE_CONNECTION_STATUS_META[normalized];
  const Icon = STATUS_ICONS[normalized] || CircleOff;

  return (
    <Badge variant={meta.variant} size={size} className="inline-flex items-center gap-1.5">
      <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
      <span>{meta.label}</span>
    </Badge>
  );
}
