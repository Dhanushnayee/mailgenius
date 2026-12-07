import { useCallback, useState } from 'react';
import { gmailService } from '@/services/gmailService';

/**
 * React hook for uploading, tracking, and deleting private Phase 16 outgoing
 * Gmail attachments via `/api/v1/gmail/attachments/*`.
 */
export function useGmailAttachments({ initialAttachments = [], draftId = null } = {}) {
  const [attachments, setAttachments] = useState(initialAttachments);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [removingId, setRemovingId] = useState(null);
  const [error, setError] = useState('');

  const uploadFile = useCallback(
    async (file, { targetDraftId = draftId } = {}) => {
      setUploading(true);
      setUploadProgress(0);
      setError('');
      try {
        const uploaded = await gmailService.uploadOutgoingAttachment(file, {
          draftId: targetDraftId,
          onUploadProgress: (pct) => setUploadProgress(pct),
        });
        if (uploaded) {
          setAttachments((prev) => [...prev, uploaded]);
        }
        return uploaded;
      } catch (err) {
        const msg = err?.message || 'Unable to upload attachment.';
        setError(msg);
        throw err;
      } finally {
        setUploading(false);
        setUploadProgress(0);
      }
    },
    [draftId],
  );

  const removeAttachment = useCallback(async (attachmentId) => {
    setRemovingId(attachmentId);
    setError('');
    try {
      await gmailService.deleteOutgoingAttachment(attachmentId);
      setAttachments((prev) => prev.filter((item) => item.id !== attachmentId));
      return true;
    } catch (err) {
      const msg = err?.message || 'Unable to remove attachment.';
      setError(msg);
      return false;
    } finally {
      setRemovingId(null);
    }
  }, []);

  const clearError = useCallback(() => setError(''), []);

  return {
    attachments,
    setAttachments,
    uploading,
    uploadProgress,
    removingId,
    error,
    clearError,
    uploadFile,
    removeAttachment,
  };
}

export default useGmailAttachments;
