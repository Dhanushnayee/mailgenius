import {
  ACCOUNT_DELETION_PHRASE,
  AVATAR_ALLOWED_EXTENSIONS,
  AVATAR_ALLOWED_TYPES,
  AVATAR_MAX_SIZE_BYTES,
  AVATAR_MAX_SIZE_MB,
} from '@/constants/profileOptions';
import { validateEmail, validateFullName, validateStrongPassword } from '@/utils/authValidation';

const PHONE_REGEX = /^\+?[0-9][0-9\s().-]{5,24}$/;

export function validatePhoneNumber(value) {
  const cleaned = String(value || '').trim();
  if (!cleaned) {
    return '';
  }
  if (!PHONE_REGEX.test(cleaned)) {
    return 'Enter a valid phone number (digits, spaces, parentheses, hyphens, or leading +).';
  }
  const digitCount = cleaned.replace(/\D/g, '').length;
  if (digitCount < 7 || digitCount > 15) {
    return 'Phone number must contain between 7 and 15 digits.';
  }
  return '';
}

export function validateProfileForm(values) {
  const errors = {};
  const nameErr = validateFullName(values.full_name || '');
  if (nameErr) {
    errors.full_name = nameErr;
  }
  const phoneErr = validatePhoneNumber(values.phone_number || '');
  if (phoneErr) {
    errors.phone_number = phoneErr;
  }
  if ((values.bio || '').length > 1000) {
    errors.bio = 'Bio cannot exceed 1,000 characters.';
  }
  if (!String(values.timezone || '').trim()) {
    errors.timezone = 'Please select a valid time zone.';
  }
  return errors;
}

export function validateAvatarFile(file) {
  if (!file) {
    return 'Please choose an image file to upload.';
  }
  const name = String(file.name || '').toLowerCase();
  const hasValidExt = AVATAR_ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasValidExt) {
    return 'Unsupported file format. Please choose a JPG, PNG, or WebP image.';
  }
  if (file.type && !AVATAR_ALLOWED_TYPES.includes(file.type.toLowerCase())) {
    return 'Unsupported MIME type. Please upload a valid JPG, PNG, or WebP image.';
  }
  if (file.size === 0) {
    return 'The selected image file is empty.';
  }
  if (file.size > AVATAR_MAX_SIZE_BYTES) {
    return `Image exceeds the maximum allowed size of ${AVATAR_MAX_SIZE_MB} MB.`;
  }
  return '';
}

export function validateChangePasswordForm({ currentPassword, newPassword, confirmPassword }) {
  const errors = {};
  if (!currentPassword) {
    errors.current_password = 'Enter your current password.';
  }
  const newPassErr = validateStrongPassword(newPassword || '');
  if (newPassErr) {
    errors.new_password = newPassErr;
  } else if (currentPassword && currentPassword === newPassword) {
    errors.new_password = 'New password must differ from your current password.';
  }
  if (!confirmPassword) {
    errors.confirm_password = 'Confirm your new password.';
  } else if (newPassword !== confirmPassword) {
    errors.confirm_password = 'New password and confirmation password do not match.';
  }
  return errors;
}

export function validateEmailChangeRequestForm({ currentPassword, newEmail, currentEmail }) {
  const errors = {};
  if (!currentPassword) {
    errors.current_password = 'Enter your current password to verify your identity.';
  }
  const emailErr = validateEmail(newEmail || '');
  if (emailErr) {
    errors.new_email = emailErr;
  } else if (
    currentEmail &&
    String(newEmail).trim().toLowerCase() === String(currentEmail).trim().toLowerCase()
  ) {
    errors.new_email = 'New email address must be different from your current email.';
  }
  return errors;
}

export function validateAccountDeletionConfirm({ currentPassword, confirmationPhrase }) {
  const errors = {};
  if (!currentPassword) {
    errors.current_password = 'Enter your current password to confirm deletion.';
  }
  if (String(confirmationPhrase || '').trim() !== ACCOUNT_DELETION_PHRASE) {
    errors.confirmation_phrase = `Type "${ACCOUNT_DELETION_PHRASE}" exactly to confirm.`;
  }
  return errors;
}

export function formatFileSize(bytes) {
  const size = Number(bytes) || 0;
  if (size < 1024) {
    return `${size} B`;
  }
  if (size < 1024 * 1024) {
    return `${(size / 1024).toFixed(1)} KB`;
  }
  return `${(size / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatAccountDate(isoString, dateFormat = 'MMM D, YYYY') {
  if (!isoString) {
    return 'Not available';
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return 'Not available';
  }
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  switch (dateFormat) {
    case 'YYYY-MM-DD':
      return `${year}-${month}-${day}`;
    case 'MM/DD/YYYY':
      return `${month}/${day}/${year}`;
    case 'DD/MM/YYYY':
      return `${day}/${month}/${year}`;
    default:
      return date.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
  }
}
