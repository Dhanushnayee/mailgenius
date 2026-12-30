import { Modal } from '../ui';
import VersionHistory from '../versions/VersionHistory';

/**
 * In-Compose Draft Version History, Checkpoint & Visual Diff Modal.
 */
export default function ComposeVersionHistoryModal({
  open,
  onClose,
  draftId,
  onVersionRestored,
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Draft Version History"
      description="Create checkpoints, compare snapshots side-by-side, or restore an earlier revision safely."
      size="xl"
    >
      <div className="max-h-[72vh] overflow-y-auto pr-1">
        <VersionHistory
          draftId={draftId}
          compact
          onVersionRestored={(res) => {
            onVersionRestored?.(res);
            onClose?.();
          }}
        />
      </div>
    </Modal>
  );
}
