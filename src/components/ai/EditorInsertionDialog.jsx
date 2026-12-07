import { Dialog } from '@/components/ui';

/**
 * Confirmation dialog guarding destructive content replacement in the editor
 * or standalone input. Clearly distinguishes selected-text vs full-body replacement.
 */
export default function EditorInsertionDialog({
  open = false,
  onClose,
  onConfirm,
  selectionScope = 'full_body',
  mode = 'compose',
}) {
  const isSelection = mode === 'compose' && selectionScope === 'selection';

  const title = isSelection
    ? 'Replace selected text in draft?'
    : mode === 'compose'
      ? 'Replace current email body?'
      : 'Replace original input with improved text?';

  const description = isSelection
    ? 'Only your highlighted text range will be replaced with the improved text. Surrounding email content, subject line, recipients, and attachments remain untouched.'
    : mode === 'compose'
      ? 'This replaces the current email body in your composer with the improved version. Your subject line, recipients, CC/BCC, draft ID, and attachments remain unchanged.'
      : 'This replaces the text in the input area with the improved version so you can run another refinement pass.';

  return (
    <Dialog
      open={open}
      onClose={onClose}
      onConfirm={onConfirm}
      title={title}
      description={description}
      confirmLabel={isSelection ? 'Replace selection' : 'Replace content'}
      cancelLabel="Cancel"
      intent="default"
    />
  );
}
