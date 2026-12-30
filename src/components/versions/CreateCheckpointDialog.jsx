import { useState } from 'react';
import { BookmarkPlus } from 'lucide-react';
import { Button, Input, Modal } from '../ui';

export default function CreateCheckpointDialog({
  open,
  loading = false,
  onClose,
  onSubmit,
}) {
  const [description, setDescription] = useState('');

  const handleSave = async (e) => {
    e.preventDefault();
    await onSubmit?.(description.trim() || 'Manual checkpoint');
    setDescription('');
    onClose?.();
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Save Version Checkpoint"
      description="Capture a named snapshot of this draft so you can compare or restore it later."
      size="sm"
    >
      <form onSubmit={handleSave} className="space-y-4">
        <div className="space-y-1.5">
          <label
            htmlFor="checkpoint-note"
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            Checkpoint Description (optional)
          </label>
          <Input
            id="checkpoint-note"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="e.g., Before executive tone rewrite"
            maxLength={240}
          />
        </div>

        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={loading} className="gap-1.5">
            <BookmarkPlus className="h-4 w-4" />
            {loading ? 'Saving...' : 'Save Checkpoint'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
