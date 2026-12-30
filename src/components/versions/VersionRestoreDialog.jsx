import { formatRelativeOrShortDate } from '../../constants/phase13Management';
import { Dialog } from '../ui';

export default function VersionRestoreDialog({
  version,
  open,
  loading = false,
  onClose,
  onConfirm,
}) {
  if (!version) return null;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Restore Version ${version.version_number}?`}
      description={`Restoring Version ${version.version_number} (saved ${formatRelativeOrShortDate(
        version.created_at
      )}) will update the draft subject and body while preserving your recipients, attachments, and full version history by saving a new version automatically.`}
      confirmLabel={loading ? 'Restoring...' : `Restore Version ${version.version_number}`}
      intent="primary"
      loading={loading}
      onConfirm={() => onConfirm?.(version)}
    />
  );
}
