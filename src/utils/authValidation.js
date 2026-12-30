/**
 * Shared client-side authentication validation and safe redirect helpers.
 * Backend remains the authoritative source of validation and security checks.
 */

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const OTP_PATTERN = /^\d{6}$/;

export function normalizeEmail(value) {
  return String(value ?? '').trim().toLowerCase();
}

export function validateEmail(value) {
  const email = normalizeEmail(value);
  if (!email) {
    return 'Email address is required.';
  }
  if (email.length > 255 || !EMAIL_PATTERN.test(email)) {
    return 'Enter a valid email address.';
  }
  return '';
}

/**
 * Extract numeric digits only, truncated to maxLength (default 6 for OTP codes).
 */
export function extractDigits(value, maxLength = 6) {
  return String(value ?? '')
    .replace(/\D/g, '')
    .slice(0, maxLength);
}

/**
 * Partially mask an email address for UI verification callouts (e.g. example@gmail.com -> ex***le@gmail.com).
 */
export function maskEmailAddress(value) {
  const email = normalizeEmail(value);
  const atIndex = email.indexOf('@');
  if (atIndex <= 0 || atIndex === email.length - 1) {
    return '';
  }
  const local = email.slice(0, atIndex);
  const domain = email.slice(atIndex + 1);
  if (local.length <= 1) {
    return `${local}***@${domain}`;
  }
  if (local.length <= 3) {
    return `${local[0]}***@${domain}`;
  }
  if (local.length <= 5) {
    return `${local.slice(0, 2)}***@${domain}`;
  }
  return `${local.slice(0, 2)}***${local.slice(-2)}@${domain}`;
}

export function getPasswordRequirements(password = '') {
  const raw = String(password);
  return [
    { id: 'length', label: 'At least 10 characters', met: raw.length >= 10 },
    { id: 'upper', label: 'One uppercase letter', met: /[A-Z]/.test(raw) },
    { id: 'lower', label: 'One lowercase letter', met: /[a-z]/.test(raw) },
    { id: 'digit', label: 'One number', met: /\d/.test(raw) },
    { id: 'symbol', label: 'One special character', met: /[^A-Za-z0-9]/.test(raw) },
  ];
}

export function validateStrongPassword(password) {
  const raw = String(password ?? '');
  if (!raw) {
    return 'Password is required.';
  }
  if (raw.length > 128) {
    return 'Password must be 128 characters or fewer.';
  }
  const failed = getPasswordRequirements(raw).find((rule) => !rule.met);
  if (failed) {
    return `Password must contain: ${failed.label.toLowerCase()}.`;
  }
  return '';
}

export function validateFullName(value) {
  const cleanedName = String(value ?? '').trim().replace(/\s+/g, ' ');
  if (!cleanedName) {
    return 'Full name is required.';
  }
  if (cleanedName.length < 2) {
    return 'Full name must be at least 2 characters.';
  }
  if (cleanedName.length > 150) {
    return 'Full name must be 150 characters or fewer.';
  }
  return '';
}

export function validateRegistrationForm({
  fullName,
  email,
  password,
  confirmPassword,
  termsAccepted,
}) {
  const errors = {};
  const nameErr = validateFullName(fullName);
  if (nameErr) {
    errors.fullName = nameErr;
  }

  const emailErr = validateEmail(email);
  if (emailErr) {
    errors.email = emailErr;
  }

  const passwordErr = validateStrongPassword(password);
  if (passwordErr) {
    errors.password = passwordErr;
  }

  if (!confirmPassword) {
    errors.confirmPassword = 'Please confirm your password.';
  } else if (password !== confirmPassword) {
    errors.confirmPassword = 'Passwords do not match.';
  }

  if (!termsAccepted) {
    errors.termsAccepted = 'You must accept the terms and conditions to create an account.';
  }

  return errors;
}

export function validateLoginForm({ email, password }) {
  const errors = {};
  const emailErr = validateEmail(email);
  if (emailErr) {
    errors.email = emailErr;
  }
  if (!password) {
    errors.password = 'Password is required.';
  }
  return errors;
}

export function validateOtpForm({ email, otp }) {
  const errors = {};
  const emailErr = validateEmail(email);
  if (emailErr) {
    errors.email = emailErr;
  }
  const cleanedOtp = String(otp ?? '').trim();
  if (!cleanedOtp) {
    errors.otp = 'Enter the 6-digit verification code from your email.';
  } else if (!OTP_PATTERN.test(cleanedOtp)) {
    errors.otp = 'Verification code must be exactly 6 digits.';
  }
  return errors;
}

export function validatePasswordResetConfirmForm({ email, token, newPassword, confirmPassword }) {
  const errors = {};
  const emailErr = validateEmail(email);
  if (emailErr) {
    errors.email = emailErr;
  }
  const cleanedToken = String(token ?? '').trim();
  if (!cleanedToken) {
    errors.token = 'Reset token is required.';
  } else if (cleanedToken.length < 16) {
    errors.token = 'Enter the complete reset token sent to your email.';
  }
  const pwErr = validateStrongPassword(newPassword);
  if (pwErr) {
    errors.newPassword = pwErr;
  }
  if (!confirmPassword) {
    errors.confirmPassword = 'Please confirm your new password.';
  } else if (newPassword !== confirmPassword) {
    errors.confirmPassword = 'Passwords do not match.';
  }
  return errors;
}

/**
 * Extract the first error string from DRF's field error maps.
 */
export function extractFieldErrors(apiErrors, fieldMap = {}) {
  if (!apiErrors || typeof apiErrors !== 'object') {
    return {};
  }
  const mapped = {};
  for (const [key, value] of Object.entries(apiErrors)) {
    const targetKey = fieldMap[key] || key;
    if (Array.isArray(value) && value.length > 0) {
      mapped[targetKey] = String(value[0]);
    } else if (typeof value === 'string' && key !== 'code' && key !== 'request_id') {
      mapped[targetKey] = value;
    }
  }
  return mapped;
}

/**
 * Sanitize post-login redirects strictly to internal relative paths (prevents open redirects).
 */
export function getSafeRedirectPath(candidate, fallback = '/app/dashboard') {
  if (typeof candidate !== 'string') {
    return fallback;
  }
  const trimmed = candidate.trim();
  if (
    !trimmed.startsWith('/') ||
    trimmed.startsWith('//') ||
    trimmed.startsWith('/\\') ||
    trimmed.includes('://') ||
    /[\r\n]/.test(trimmed)
  ) {
    return fallback;
  }
  const authPaths = ['/login', '/register', '/verify-email', '/forgot-password', '/reset-password'];
  if (authPaths.some((p) => trimmed === p || trimmed.startsWith(`${p}?`))) {
    return fallback;
  }
  return trimmed;
}

export function getUserInitials(user) {
  if (!user) {
    return 'U';
  }
  const name = String(user.full_name || `${user.first_name || ''} ${user.last_name || ''}`).trim();
  if (name) {
    const parts = name.split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  }
  if (user.email) {
    return user.email.slice(0, 2).toUpperCase();
  }
  return 'U';
}
