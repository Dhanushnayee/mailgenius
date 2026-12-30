/**
 * Phase 17 shared constants, catalogs, limits, and transparent product disclaimers.
 */

export const ATS_ESTIMATE_DISCLAIMER =
  'Application-generated estimate only. This score reflects transparent structure, clarity, and keyword-coverage criteria and does not represent a real employer ATS output or guarantee interviews.';

export const DOCUMENT_COMPARISON_DISCLAIMER =
  'Automated textual comparison only. This output is provided for informational review and does not constitute legal advice, formal contract review, or a determination of legal equivalence.';

export const VOICE_PRIVACY_DISCLOSURE =
  'Browser speech recognition may transmit microphone audio to your browser vendor’s cloud speech service depending on your browser and OS. On-device-only processing is not guaranteed. When server transcription is enabled and invoked explicitly, uploaded audio is processed without persistent audio storage.';

export const OCR_LIMITATION_NOTE =
  'This PDF appears scanned or image-only without sufficient selectable text. OCR is not enabled in this environment, so no text was fabricated.';

export const RESUME_ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt'];
export const RESUME_MAX_FILE_SIZE_MB = 10;

export const DOCUMENT_ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.csv', '.xlsx'];
export const DOCUMENT_MAX_FILE_SIZE_MB = 15;

export const AUDIO_ACCEPTED_EXTENSIONS = ['.webm', '.wav', '.mp3', '.ogg', '.m4a', '.mp4', '.flac'];
export const VOICE_MAX_AUDIO_MB = 10;

export const DOCUMENT_SUMMARY_STYLES = [
  { id: 'short', label: 'Short Summary', hint: '2–4 sentence core overview' },
  { id: 'detailed', label: 'Detailed Summary', hint: 'Thorough multi-paragraph breakdown' },
  { id: 'bullet', label: 'Bullet Points', hint: 'Crisp scannable bullet highlights' },
  { id: 'executive', label: 'Executive Summary', hint: 'Bottom line, decisions, and risks' },
  { id: 'key_points', label: 'Key Points & Facts', hint: 'People, dates, figures, and terms' },
  { id: 'section_wise', label: 'Section-Wise', hint: 'Organized by headings or pages' },
];

export const RESUME_IMPROVE_FOCUS_OPTIONS = [
  { id: 'overall', label: 'Overall Resume Polish' },
  { id: 'summary', label: 'Professional Summary' },
  { id: 'experience_bullets', label: 'Experience Bullet Points' },
  { id: 'projects', label: 'Projects & Impact' },
  { id: 'skills', label: 'Skills Presentation' },
  { id: 'formatting_grammar', label: 'Formatting & Grammar' },
];

export const DEFAULT_VOICE_LANGUAGES = [
  { code: 'en-US', short_code: 'en', name: 'English (US)', native_name: 'English (US)', rtl: false },
  { code: 'en-IN', short_code: 'en', name: 'English (India)', native_name: 'English (India)', rtl: false },
  { code: 'te-IN', short_code: 'te', name: 'Telugu', native_name: 'తెలుగు', rtl: false },
  { code: 'hi-IN', short_code: 'hi', name: 'Hindi', native_name: 'हिन्दी', rtl: false },
  { code: 'ta-IN', short_code: 'ta', name: 'Tamil', native_name: 'தமிழ்', rtl: false },
  { code: 'kn-IN', short_code: 'kn', name: 'Kannada', native_name: 'ಕನ್ನಡ', rtl: false },
  { code: 'ml-IN', short_code: 'ml', name: 'Malayalam', native_name: 'മലയാളം', rtl: false },
  { code: 'bn-IN', short_code: 'bn', name: 'Bengali', native_name: 'বাংলা', rtl: false },
  { code: 'mr-IN', short_code: 'mr', name: 'Marathi', native_name: 'मराठी', rtl: false },
  { code: 'gu-IN', short_code: 'gu', name: 'Gujarati', native_name: 'ગુજરાતી', rtl: false },
  { code: 'pa-IN', short_code: 'pa', name: 'Punjabi', native_name: 'ਪੰਜਾਬੀ', rtl: false },
  { code: 'ur-IN', short_code: 'ur', name: 'Urdu', native_name: 'اردو', rtl: true },
];

export const VOICE_EMAIL_PURPOSES = [
  { id: 'professional', label: 'Professional Email' },
  { id: 'meeting_request', label: 'Meeting Request' },
  { id: 'leave_request', label: 'Leave Request' },
  { id: 'job_application', label: 'Job Application' },
  { id: 'follow_up', label: 'Follow-Up' },
  { id: 'thank_you', label: 'Thank-You' },
  { id: 'apology', label: 'Apology' },
  { id: 'business_inquiry', label: 'Business Inquiry' },
  { id: 'info_request', label: 'Information Request' },
  { id: 'general', label: 'General Email' },
];

export const VOICE_EMAIL_TONES = [
  { id: 'professional', label: 'Professional' },
  { id: 'formal', label: 'Formal' },
  { id: 'friendly', label: 'Friendly' },
  { id: 'polite', label: 'Polite' },
  { id: 'casual', label: 'Casual' },
  { id: 'confident', label: 'Confident' },
  { id: 'direct', label: 'Direct' },
  { id: 'empathetic', label: 'Empathetic' },
  { id: 'apologetic', label: 'Apologetic' },
  { id: 'appreciative', label: 'Appreciative' },
];

export const VOICE_EMAIL_FORMALITIES = [
  { id: 'very_formal', label: 'Very Formal' },
  { id: 'formal', label: 'Formal' },
  { id: 'balanced', label: 'Balanced' },
  { id: 'relaxed', label: 'Relaxed' },
];

export const VOICE_EMAIL_LENGTHS = [
  { id: 'short', label: 'Short' },
  { id: 'medium', label: 'Medium' },
  { id: 'detailed', label: 'Detailed' },
];

export function formatBytes(bytes) {
  const num = Number(bytes) || 0;
  if (num < 1024) return `${num} B`;
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`;
  return `${(num / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatRelativeDate(iso) {
  if (!iso) return '—';
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return '—';
  return parsed.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function getStatusBadgeVariant(status) {
  switch (status) {
    case 'completed':
      return 'success';
    case 'ocr_required':
    case 'password_protected':
    case 'extraction_insufficient':
      return 'warning';
    case 'failed':
      return 'error';
    case 'processing':
    case 'pending':
      return 'info';
    default:
      return 'neutral';
  }
}

export function getStatusLabel(status) {
  switch (status) {
    case 'completed':
      return 'Ready';
    case 'ocr_required':
      return 'OCR Required';
    case 'password_protected':
      return 'Password Protected';
    case 'extraction_insufficient':
      return 'No Readable Text';
    case 'processing':
      return 'Processing';
    case 'pending':
      return 'Pending';
    case 'failed':
      return 'Failed';
    default:
      return status || 'Unknown';
  }
}
