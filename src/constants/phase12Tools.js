/**
 * Authoritative Phase 12 frontend catalogs matching backend/apps/ai_engine/constants.py.
 * Covers Smart Reply, Email Summarization, Email Translation, and Subject Generator.
 */

export const PHASE12_MIN_EMAIL_CHARS = 5;
export const PHASE12_MAX_EMAIL_CHARS = 15000;
export const PHASE12_MAX_CONTEXT_CHARS = 4000;
export const PHASE12_MAX_INSTRUCTIONS_CHARS = 1500;
export const PHASE12_MAX_PURPOSE_CHARS = 500;

export const SMART_REPLY_OBJECTIVES = [
  { id: 'positive_response', label: 'Positive Response', hint: 'Warm, affirmative reply' },
  { id: 'negative_response', label: 'Negative Response', hint: 'Clear, respectful decline' },
  { id: 'neutral_response', label: 'Neutral Response', hint: 'Balanced acknowledgment' },
  { id: 'accept_invitation', label: 'Accept Invitation', hint: 'Confirm attendance politely' },
  { id: 'decline_invitation', label: 'Decline Invitation', hint: 'Decline with gratitude' },
  { id: 'request_additional_info', label: 'Request Info', hint: 'Ask for needed details' },
  { id: 'confirm_appointment', label: 'Confirm Appointment', hint: 'Verify stated schedule' },
  { id: 'reschedule_meeting', label: 'Reschedule Meeting', hint: 'Request a new time' },
  { id: 'thank_sender', label: 'Thank Sender', hint: 'Express appreciation' },
  { id: 'apologize', label: 'Apologize', hint: 'Sincere, accountable note' },
  { id: 'provide_update', label: 'Provide Update', hint: 'Share factual status' },
  { id: 'request_clarification', label: 'Request Clarification', hint: 'Clarify open questions' },
  { id: 'follow_up', label: 'Follow Up', hint: 'Polite status check-in' },
  { id: 'custom', label: 'Custom Response', hint: 'Follow your instructions' },
];

export const SUMMARY_FORMATS = [
  { id: 'short', label: 'Short Summary', description: 'Compact overview of core message' },
  { id: 'detailed', label: 'Detailed Summary', description: 'Thorough coverage of all points' },
  { id: 'bullet_points', label: 'Bullet-Point Summary', description: 'Scannable structured highlights' },
  { id: 'executive', label: 'Executive Summary', description: 'Bottom line, decisions, and risks' },
  { id: 'key_information', label: 'Key Information', description: 'Names, dates, amounts, and references' },
  { id: 'action_items', label: 'Action Items', description: 'Tasks, explicit owners, and due dates' },
];

export const SUMMARY_LENGTHS = [
  { id: 'very_short', label: 'Very Short', hint: '1–2 sentences' },
  { id: 'short', label: 'Short', hint: '2–4 sentences' },
  { id: 'medium', label: 'Medium', hint: '1–2 paragraphs' },
  { id: 'detailed', label: 'Detailed', hint: 'Full breakdown' },
];

export const TRANSLATION_LANGUAGES = [
  { code: 'en', name: 'English', nativeName: 'English', rtl: false },
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', rtl: false },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', rtl: false },
  { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்', rtl: false },
  { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ', rtl: false },
  { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം', rtl: false },
  { code: 'bn', name: 'Bengali', nativeName: 'বাংলা', rtl: false },
  { code: 'mr', name: 'Marathi', nativeName: 'मराठी', rtl: false },
  { code: 'gu', name: 'Gujarati', nativeName: 'ગુજરાતી', rtl: false },
  { code: 'pa', name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', rtl: false },
  { code: 'ur', name: 'Urdu', nativeName: 'اردو', rtl: true },
  { code: 'es', name: 'Spanish', nativeName: 'Español', rtl: false },
  { code: 'fr', name: 'French', nativeName: 'Français', rtl: false },
  { code: 'de', name: 'German', nativeName: 'Deutsch', rtl: false },
  { code: 'pt', name: 'Portuguese', nativeName: 'Português', rtl: false },
  { code: 'ja', name: 'Japanese', nativeName: '日本語', rtl: false },
  { code: 'ko', name: 'Korean', nativeName: '한국어', rtl: false },
  { code: 'zh', name: 'Chinese', nativeName: '中文', rtl: false },
  { code: 'ar', name: 'Arabic', nativeName: 'العربية', rtl: true },
  { code: 'ru', name: 'Russian', nativeName: 'Русский', rtl: false },
];

export const TRANSLATION_MODES = [
  { id: 'natural', label: 'Natural Translation', hint: 'Idiomatic and fluent' },
  { id: 'formal', label: 'Formal Translation', hint: 'Respectful official register' },
  { id: 'professional', label: 'Professional Translation', hint: 'Polished workplace style' },
  { id: 'simple', label: 'Simple Language', hint: 'Clear and accessible phrasing' },
  { id: 'literal', label: 'Literal Translation', hint: 'Close to original wording' },
];

export const SUBJECT_CATEGORIES = [
  { id: 'professional', label: 'Professional' },
  { id: 'business', label: 'Business' },
  { id: 'academic', label: 'Academic' },
  { id: 'job_application', label: 'Job Application' },
  { id: 'internship', label: 'Internship' },
  { id: 'meeting_request', label: 'Meeting Request' },
  { id: 'follow_up', label: 'Follow-up' },
  { id: 'customer_communication', label: 'Customer Communication' },
  { id: 'personal', label: 'Personal' },
  { id: 'general', label: 'General' },
];

export const PHASE12_OPERATION_LABELS = {
  smart_reply: 'Smart Reply',
  email_summarize: 'Email Summarizer',
  email_translate: 'Email Translator',
  subject_generation: 'Subject Generator',
};
