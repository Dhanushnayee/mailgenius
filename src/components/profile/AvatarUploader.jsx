import { useEffect, useRef, useState } from 'react';
import { Camera, Trash2, Upload, X } from 'lucide-react';
import { Avatar, Button, Dialog } from '@/components/ui';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import { AVATAR_ACCEPT_ATTR, AVATAR_MAX_SIZE_MB } from '@/constants/profileOptions';
import { resolveAvatarUrl } from '@/services/profileService';
import { formatFileSize, validateAvatarFile } from '@/utils/profileValidation';

/**
 * Reusable private avatar uploader with client validation, local preview before save,
 * replace support, and confirmed removal.
 */
export default function AvatarUploader({
  displayName = '',
  initials = '',
  avatarUrl = '',
  hasAvatar = false,
  avatarSizeBytes = 0,
  onUpload,
  onRemove,
  disabled = false,
}) {
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [error, setError] = useState('');
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [confirmRemoveOpen, setConfirmRemoveOpen] = useState(false);

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith('blob:')) {
        window.URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const clearPendingSelection = () => {
    if (previewUrl && previewUrl.startsWith('blob:')) {
      window.URL.revokeObjectURL(previewUrl);
    }
    setSelectedFile(null);
    setPreviewUrl('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];
    setError('');
    if (!file) {
      return;
    }

    const validationError = validateAvatarFile(file);
    if (validationError) {
      setError(validationError);
      clearPendingSelection();
      return;
    }

    if (previewUrl && previewUrl.startsWith('blob:')) {
      window.URL.revokeObjectURL(previewUrl);
    }
    const nextUrl = window.URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(nextUrl);
  };

  const handleSaveAvatar = async () => {
    if (!selectedFile || uploading) {
      return;
    }
    setUploading(true);
    setError('');
    try {
      await onUpload(selectedFile);
      clearPendingSelection();
    } catch (err) {
      const serverMsg =
        err?.errors?.avatar?.[0] || err?.message || 'Unable to upload profile picture.';
      setError(serverMsg);
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmRemove = async () => {
    if (removing) {
      return;
    }
    setRemoving(true);
    setError('');
    try {
      await onRemove();
      clearPendingSelection();
      setConfirmRemoveOpen(false);
    } catch (err) {
      setError(err?.message || 'Unable to remove profile picture.');
    } finally {
      setRemoving(false);
    }
  };

  const activeSrc = previewUrl || (hasAvatar ? resolveAvatarUrl(avatarUrl) : '');
  const busy = disabled || uploading || removing;

  return (
    <div className="space-y-3">
      <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center">
        <div className="relative">
          <Avatar
            src={activeSrc}
            name={displayName}
            initials={initials}
            alt={displayName ? `${displayName} profile picture` : 'Profile picture'}
            size="2xl"
          />
          {previewUrl && (
            <span className="absolute -bottom-1 left-1/2 -translate-x-1/2 rounded-[var(--radius-sm)] border border-[var(--color-primary-soft-border)] bg-[var(--color-primary-soft)] px-1.5 py-0.5 text-[10px] font-semibold whitespace-nowrap text-[var(--color-primary-soft-text)]">
              Preview
            </span>
          )}
        </div>

        <div className="min-w-0 flex-1 space-y-2">
          <div>
            <p className="text-sm font-medium text-[var(--color-text-primary)]">Profile picture</p>
            <p className="text-xs text-[var(--color-text-secondary)]">
              JPG, PNG, or WebP up to {AVATAR_MAX_SIZE_MB} MB. Images are resized and stripped of
              embedded location metadata on upload.
            </p>
            {selectedFile ? (
              <p className="mt-1 text-xs font-medium text-[var(--color-primary-soft-text)]">
                Ready to save: {selectedFile.name} ({formatFileSize(selectedFile.size)})
              </p>
            ) : (
              hasAvatar &&
              avatarSizeBytes > 0 && (
                <p className="mt-1 text-xs text-[var(--color-text-muted)]">
                  Current private upload · {formatFileSize(avatarSizeBytes)}
                </p>
              )
            )}
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept={AVATAR_ACCEPT_ATTR}
            onChange={handleFileChange}
            disabled={busy}
            aria-label="Choose profile picture file"
            className="sr-only"
          />

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              leftIcon={<Camera className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={() => fileInputRef.current?.click()}
            >
              {selectedFile ? 'Choose another' : hasAvatar ? 'Replace photo' : 'Choose photo'}
            </Button>

            {selectedFile && (
              <>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  loading={uploading}
                  disabled={busy}
                  leftIcon={!uploading ? <Upload className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
                  onClick={handleSaveAvatar}
                >
                  {uploading ? 'Uploading...' : 'Save photo'}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={busy}
                  leftIcon={<X className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  onClick={() => {
                    clearPendingSelection();
                    setError('');
                  }}
                >
                  Cancel preview
                </Button>
              </>
            )}

            {hasAvatar && !selectedFile && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={busy}
                leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => setConfirmRemoveOpen(true)}
                className="text-[var(--color-error-text)] hover:text-[var(--color-error-text)]"
              >
                Remove
              </Button>
            )}
          </div>
        </div>
      </div>

      <AuthStatusBanner variant="error" message={error} />

      <Dialog
        open={confirmRemoveOpen}
        onClose={() => !removing && setConfirmRemoveOpen(false)}
        onConfirm={handleConfirmRemove}
        title="Remove profile picture?"
        description="Your uploaded photo will be deleted from storage and replaced with your account initials."
        confirmLabel={removing ? 'Removing...' : 'Remove photo'}
        cancelLabel="Cancel"
        intent="destructive"
      />
    </div>
  );
}
