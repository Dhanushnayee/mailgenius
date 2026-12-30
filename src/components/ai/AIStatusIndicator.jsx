import { AlertCircle, CheckCircle2, PauseCircle, Wrench } from 'lucide-react';
import { Badge } from '@/components/ui';

const STATUS_META = {
  ready: {
    label: 'Configured & Ready',
    variant: 'success',
    icon: CheckCircle2,
  },
  not_configured: {
    label: 'Not Configured',
    variant: 'warning',
    icon: AlertCircle,
  },
  disabled: {
    label: 'Disabled',
    variant: 'neutral',
    icon: PauseCircle,
  },
  sdk_missing: {
    label: 'SDK Missing',
    variant: 'error',
    icon: Wrench,
  },
  invalid_configuration: {
    label: 'Configuration Issue',
    variant: 'error',
    icon: AlertCircle,
  },
};

/**
 * Compact semantic status badge reflecting real server-side AI readiness.
 */
export default function AIStatusIndicator({ status = 'not_configured', className }) {
  const meta = STATUS_META[status] || STATUS_META.not_configured;
  const Icon = meta.icon;

  return (
    <Badge
      variant={meta.variant}
      icon={<Icon className="h-3.5 w-3.5" strokeWidth={1.75} />}
      className={className}
    >
      {meta.label}
    </Badge>
  );
}
