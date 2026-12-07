import { useRef } from 'react';
import Modal from '@/components/ui/Modal';
import Button from '@/components/ui/Button';

/**
 * Structured confirmation or informational Dialog built on Modal.
 * Defaults initial keyboard focus to the Cancel button for destructive actions.
 */
export default function Dialog({
  open = false,
  onClose,
  onConfirm,
  title,
  description = '',
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  intent = 'primary',
  loading = false,
  children = null,
}) {
  const cancelRef = useRef(null);
  const isDestructive = intent === 'destructive';

  return (
    <Modal
      open={open}
      onClose={loading ? undefined : onClose}
      closeOnBackdrop={!loading}
      closeOnEsc={!loading}
      title={title}
      description={description}
      size="sm"
      initialFocusRef={isDestructive ? cancelRef : null}
      footer={
        <>
          <Button ref={cancelRef} variant="outline" size="sm" onClick={onClose} disabled={loading}>
            {cancelLabel}
          </Button>
          {onConfirm && (
            <Button
              variant={isDestructive ? 'destructive' : 'primary'}
              size="sm"
              loading={loading}
              onClick={onConfirm}
            >
              {confirmLabel}
            </Button>
          )}
        </>
      }
    >
      {children}
    </Modal>
  );
}
