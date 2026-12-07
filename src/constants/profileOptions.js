/**
 * Authoritative option lists for Phase 06 User Profiles, Onboarding, and Preferences.
 * Values mirror backend/apps/accounts/constants.py 1:1.
 */

export const AVATAR_MAX_SIZE_MB = 2;
export const AVATAR_MAX_SIZE_BYTES = AVATAR_MAX_SIZE_MB * 1024 * 1024;
export const AVATAR_ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const AVATAR_ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp'];
export const AVATAR_ACCEPT_ATTR = 'image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp';

export const ACCOUNT_DELETION_PHRASE = 'DELETE MY ACCOUNT';

export const INDUSTRY_OPTIONS = [
  { value: '', label: 'Select an industry' },
  { value: 'technology', label: 'Technology & Software' },
  { value: 'finance', label: 'Finance & Banking' },
  { value: 'healthcare', label: 'Healthcare & Life Sciences' },
  { value: 'education', label: 'Education & Research' },
  { value: 'consulting', label: 'Consulting & Advisory' },
  { value: 'marketing', label: 'Marketing & Media' },
  { value: 'sales_commerce', label: 'Sales & E-Commerce' },
  { value: 'human_resources', label: 'Human Resources & Recruiting' },
  { value: 'legal', label: 'Legal & Compliance' },
  { value: 'manufacturing', label: 'Manufacturing & Engineering' },
  { value: 'customer_service', label: 'Customer Support & Operations' },
  { value: 'nonprofit', label: 'Non-Profit & Government' },
  { value: 'creative', label: 'Design & Creative Services' },
  { value: 'other', label: 'Other' },
];

export const EXPERIENCE_LEVEL_OPTIONS = [
  { value: '', label: 'Select experience level' },
  { value: 'student', label: 'Student / Intern' },
  { value: 'entry', label: 'Entry level (0–2 years)' },
  { value: 'mid', label: 'Mid level (3–5 years)' },
  { value: 'senior', label: 'Senior (6–10 years)' },
  { value: 'lead', label: 'Lead / Manager (10+ years)' },
  { value: 'executive', label: 'Director / Executive' },
];

export const EMPLOYMENT_STATUS_OPTIONS = [
  { value: '', label: 'Select employment status' },
  { value: 'student', label: 'Student' },
  { value: 'job_seeking', label: 'Actively job seeking' },
  { value: 'employed_full_time', label: 'Employed full-time' },
  { value: 'employed_part_time', label: 'Employed part-time' },
  { value: 'freelancer', label: 'Freelancer / Consultant' },
  { value: 'business_owner', label: 'Business owner / Founder' },
  { value: 'other', label: 'Other' },
];

export const EDUCATION_LEVEL_OPTIONS = [
  { value: '', label: 'Select education level' },
  { value: 'high_school', label: 'High school / Secondary' },
  { value: 'associate', label: 'Associate degree / Diploma' },
  { value: 'bachelor', label: "Bachelor's degree" },
  { value: 'master', label: "Master's degree" },
  { value: 'doctorate', label: 'Doctorate / PhD' },
  { value: 'bootcamp', label: 'Professional certification / Bootcamp' },
  { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];

export const LANGUAGE_OPTIONS = [
  { value: 'en', label: 'English' },
  { value: 'es', label: 'Spanish' },
  { value: 'fr', label: 'French' },
  { value: 'de', label: 'German' },
  { value: 'pt', label: 'Portuguese' },
  { value: 'it', label: 'Italian' },
  { value: 'hi', label: 'Hindi' },
  { value: 'te', label: 'Telugu' },
  { value: 'ta', label: 'Tamil' },
  { value: 'zh', label: 'Chinese (Simplified)' },
  { value: 'ja', label: 'Japanese' },
  { value: 'ko', label: 'Korean' },
  { value: 'ar', label: 'Arabic' },
];

export const EMAIL_TONE_OPTIONS = [
  {
    value: 'professional',
    label: 'Professional',
    description: 'Clear, polished, and dependable for everyday business emails.',
  },
  {
    value: 'formal',
    label: 'Formal',
    description: 'Elevated, structured phrasing for executives and institutions.',
  },
  {
    value: 'friendly',
    label: 'Friendly',
    description: 'Warm, approachable, and collaborative while staying respectful.',
  },
  {
    value: 'casual',
    label: 'Casual',
    description: 'Relaxed, conversational notes for close teammates or contacts.',
  },
  {
    value: 'persuasive',
    label: 'Persuasive',
    description: 'Compelling, action-oriented framing for outreach and proposals.',
  },
  {
    value: 'polite',
    label: 'Polite',
    description: 'Courteous, thoughtful language for delicate requests or declines.',
  },
  {
    value: 'custom',
    label: 'Custom',
    description: 'Define your own tone guidance for future AI-assisted drafts.',
  },
];

export const EMAIL_LENGTH_OPTIONS = [
  {
    value: 'short',
    label: 'Short',
    description: 'Quick, scannable replies (2–4 concise sentences).',
  },
  {
    value: 'medium',
    label: 'Medium',
    description: 'Balanced detail and context (1–3 short paragraphs).',
  },
  {
    value: 'detailed',
    label: 'Detailed',
    description: 'Thorough explanations, structured bullets, and next steps.',
  },
];

export const FORMALITY_OPTIONS = [
  { value: 'very_formal', label: 'Very formal' },
  { value: 'formal', label: 'Formal' },
  { value: 'balanced', label: 'Balanced' },
  { value: 'relaxed', label: 'Relaxed' },
];

export const WRITING_STYLE_OPTIONS = [
  { value: 'clear_direct', label: 'Clear & direct' },
  { value: 'warm_empathetic', label: 'Warm & empathetic' },
  { value: 'executive_concise', label: 'Executive & concise' },
  { value: 'detailed_structured', label: 'Detailed & structured' },
  { value: 'persuasive_action', label: 'Persuasive & action-oriented' },
];

export const SIGNATURE_BEHAVIOR_OPTIONS = [
  { value: 'include_default', label: 'Include default signature automatically' },
  { value: 'include_new_only', label: 'Include on new emails only' },
  { value: 'manual', label: 'Ask before adding signature' },
  { value: 'none', label: 'Do not include signature' },
];

export const THEME_OPTIONS = [
  {
    value: 'light',
    label: 'Light',
    description: 'High-clarity neutral canvas for bright environments.',
  },
  {
    value: 'dark',
    label: 'Dark',
    description: 'Low-glare deep slate surfaces for extended sessions.',
  },
  {
    value: 'system',
    label: 'System',
    description: 'Automatically matches your operating system theme.',
  },
];

export const DATE_FORMAT_OPTIONS = [
  { value: 'YYYY-MM-DD', label: 'YYYY-MM-DD (2026-12-04)' },
  { value: 'MM/DD/YYYY', label: 'MM/DD/YYYY (12/04/2026)' },
  { value: 'DD/MM/YYYY', label: 'DD/MM/YYYY (04/12/2026)' },
  { value: 'MMM D, YYYY', label: 'MMM D, YYYY (Dec 4, 2026)' },
];

export const TIME_FORMAT_OPTIONS = [
  { value: '12h', label: '12-hour (2:30 PM)' },
  { value: '24h', label: '24-hour (14:30)' },
];

export const USE_CASE_OPTIONS = [
  {
    value: 'job_applications',
    label: 'Job applications',
    description: 'Cover notes, recruiter outreach, and interview thank-yous.',
  },
  {
    value: 'academic_emails',
    label: 'Academic emails',
    description: 'Professor inquiries, advisor updates, and scholarship letters.',
  },
  {
    value: 'business_communication',
    label: 'Business communication',
    description: 'Internal status updates, team announcements, and stakeholder briefs.',
  },
  {
    value: 'client_communication',
    label: 'Client communication',
    description: 'Proposals, onboarding updates, deliverables, and account reviews.',
  },
  {
    value: 'hr_communication',
    label: 'HR communication',
    description: 'Candidate screening, offer notes, and workplace correspondence.',
  },
  {
    value: 'customer_support',
    label: 'Customer support',
    description: 'Helpful troubleshooting, escalations, and resolution responses.',
  },
  {
    value: 'personal_emails',
    label: 'Personal emails',
    description: 'Everyday notes, scheduling, and community correspondence.',
  },
  {
    value: 'meeting_requests',
    label: 'Meeting requests',
    description: 'Scheduling invitations, agendas, and reschedule notices.',
  },
  {
    value: 'follow_up_emails',
    label: 'Follow-up emails',
    description: 'Polite check-ins after applications, meetings, or proposals.',
  },
  {
    value: 'other',
    label: 'Other',
    description: 'Another communication workflow unique to your needs.',
  },
];

const CURATED_TIMEZONES = [
  'UTC',
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'America/Toronto',
  'America/Vancouver',
  'America/Sao_Paulo',
  'America/Mexico_City',
  'Europe/London',
  'Europe/Dublin',
  'Europe/Paris',
  'Europe/Berlin',
  'Europe/Amsterdam',
  'Europe/Madrid',
  'Europe/Rome',
  'Europe/Zurich',
  'Europe/Stockholm',
  'Asia/Dubai',
  'Asia/Kolkata',
  'Asia/Dhaka',
  'Asia/Bangkok',
  'Asia/Singapore',
  'Asia/Hong_Kong',
  'Asia/Shanghai',
  'Asia/Tokyo',
  'Asia/Seoul',
  'Australia/Sydney',
  'Australia/Melbourne',
  'Pacific/Auckland',
  'Africa/Johannesburg',
  'Africa/Lagos',
];

export function detectBrowserTimezone() {
  try {
    const detected = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return detected || 'UTC';
  } catch {
    return 'UTC';
  }
}

export function getTimezoneOptions(extraValues = []) {
  const list = [...CURATED_TIMEZONES];
  const extras = [detectBrowserTimezone(), ...extraValues].filter(Boolean);
  for (const tz of extras) {
    if (!list.includes(tz)) {
      list.unshift(tz);
    }
  }
  return list.map((tz) => ({ value: tz, label: tz.replace(/_/g, ' ') }));
}

export const PROFILE_FIELD_LABELS = {
  full_name: 'Full name',
  avatar: 'Profile picture',
  phone_number: 'Phone number',
  country: 'Country',
  city: 'City',
  timezone: 'Time zone',
  preferred_language: 'Preferred language',
  bio: 'Bio / about',
  job_title: 'Job title',
  company: 'Company / organization',
  industry: 'Industry',
  experience_level: 'Experience level',
  employment_status: 'Employment status',
  education_level: 'Education level',
  use_cases: 'Interests & use cases',
};

export function findOptionLabel(options, value, fallback = 'Not set') {
  if (!value) {
    return fallback;
  }
  const match = options.find((opt) => opt.value === value);
  return match ? match.label : value;
}
