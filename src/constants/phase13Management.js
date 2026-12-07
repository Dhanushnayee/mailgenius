/**
 * Phase 13 Frontend Constants & Safe Client-Side Helpers
 * Email Templates, History Management, Draft Versions & Advanced Search
 */

export const TEMPLATE_CATEGORY_GROUPS = [
  {
    id: 'professional',
    label: 'Professional',
    description: 'Business inquiries, meetings, updates, proposals, and partner outreach.',
    categories: [
      { id: 'business_inquiry', label: 'Business Inquiry' },
      { id: 'meeting_request', label: 'Meeting Request' },
      { id: 'project_update', label: 'Project Update' },
      { id: 'client_communication', label: 'Client Communication' },
      { id: 'business_proposal', label: 'Business Proposal' },
      { id: 'partnership_request', label: 'Partnership Request' },
    ],
  },
  {
    id: 'academic',
    label: 'Academic',
    description: 'University, faculty, coursework, leave, and academic administration.',
    categories: [
      { id: 'professor_communication', label: 'Professor Communication' },
      { id: 'assignment_clarification', label: 'Assignment Clarification' },
      { id: 'leave_request', label: 'Leave Request' },
      { id: 'internship_request', label: 'Internship Request' },
      { id: 'recommendation_request', label: 'Recommendation Request' },
      { id: 'college_administration', label: 'College Administration' },
    ],
  },
  {
    id: 'career',
    label: 'Career',
    description: 'Job applications, recruiters, interviews, referrals, and resumes.',
    categories: [
      { id: 'job_application', label: 'Job Application' },
      { id: 'internship_application', label: 'Internship Application' },
      { id: 'recruiter_outreach', label: 'Recruiter Outreach' },
      { id: 'interview_follow_up', label: 'Interview Follow-up' },
      { id: 'referral_request', label: 'Referral Request' },
      { id: 'resume_submission', label: 'Resume Submission' },
    ],
  },
  {
    id: 'personal',
    label: 'Personal',
    description: 'Invitations, appreciation notes, apologies, and everyday requests.',
    categories: [
      { id: 'invitation', label: 'Invitation' },
      { id: 'thank_you', label: 'Thank You' },
      { id: 'apology', label: 'Apology' },
      { id: 'personal_update', label: 'Personal Update' },
      { id: 'general_request', label: 'General Request' },
    ],
  },
  {
    id: 'customer',
    label: 'Customer',
    description: 'Customer inquiries, service tickets, complaints, support, and feedback.',
    categories: [
      { id: 'customer_inquiry', label: 'Customer Inquiry' },
      { id: 'service_request', label: 'Service Request' },
      { id: 'complaint_response', label: 'Complaint Response' },
      { id: 'support_communication', label: 'Support Communication' },
      { id: 'feedback_request', label: 'Feedback Request' },
    ],
  },
  {
    id: 'custom',
    label: 'Custom',
    description: 'Flexible category for custom workflows and personal templates.',
    categories: [{ id: 'custom', label: 'Custom' }],
  },
];

export const ALL_TEMPLATE_CATEGORIES = TEMPLATE_CATEGORY_GROUPS.flatMap((group) =>
  group.categories.map((cat) => ({
    ...cat,
    group: group.id,
    groupLabel: group.label,
  }))
);

export const TEMPLATE_CATEGORY_BY_ID = Object.fromEntries(
  ALL_TEMPLATE_CATEGORIES.map((cat) => [cat.id, cat])
);

export const STANDARD_TEMPLATE_VARIABLES = [
  { variable_name: 'recipient_name', display_label: 'Recipient Name', required: true },
  { variable_name: 'sender_name', display_label: 'Sender Name', required: true },
  { variable_name: 'company_name', display_label: 'Company Name', required: false },
  { variable_name: 'role_title', display_label: 'Role Title', required: false },
  { variable_name: 'date', display_label: 'Date', required: false },
  { variable_name: 'deadline', display_label: 'Deadline', required: false },
  { variable_name: 'project_name', display_label: 'Project Name', required: false },
  { variable_name: 'meeting_time', display_label: 'Meeting Time', required: false },
  { variable_name: 'topic', display_label: 'Topic', required: false },
  { variable_name: 'organization_name', display_label: 'Organization Name', required: false },
  { variable_name: 'course_name', display_label: 'Course Name', required: false },
];

export const TEMPLATE_SORT_OPTIONS = [
  { value: 'recently_modified', label: 'Recently Modified' },
  { value: 'newest', label: 'Newest First' },
  { value: 'oldest', label: 'Oldest First' },
  { value: 'alphabetical', label: 'Alphabetical (A–Z)' },
  { value: 'most_used', label: 'Most Used' },
];

export const HISTORY_VIEW_TABS = [
  { id: 'all', label: 'All Drafts' },
  { id: 'recent_modified', label: 'Recently Modified' },
  { id: 'recent_created', label: 'Recently Created' },
  { id: 'ai_generated', label: 'AI-Assisted' },
  { id: 'favorites', label: 'Favorites' },
  { id: 'archived', label: 'Archived' },
  { id: 'trash', label: 'Trash' },
];

export const HISTORY_SORT_OPTIONS = [
  { value: 'recently_modified', label: 'Recently Modified' },
  { value: 'newest', label: 'Newest Created' },
  { value: 'oldest', label: 'Oldest Created' },
  { value: 'alphabetical', label: 'Alphabetical (A–Z)' },
];

export const DRAFT_SOURCE_LABELS = {
  manual: 'Manual',
  template: 'Template',
  ai_generated: 'AI Generated',
  ai_improved: 'AI Improved',
  smart_reply: 'Smart Reply',
  summarized: 'AI Summarized',
  translated: 'AI Translated',
  duplicated: 'Duplicated',
};

export const VERSION_SOURCE_LABELS = {
  initial: 'Initial Version',
  manual_checkpoint: 'Checkpoint',
  manual_significant_edit: 'Auto Snapshot',
  before_template_apply: 'Before Template',
  before_ai_replace: 'Before AI Update',
  before_restore: 'Before Restore',
  restored: 'Restored',
};

export const SEARCH_SCOPE_OPTIONS = [
  { value: 'all', label: 'All Items' },
  { value: 'drafts', label: 'Email Drafts' },
  { value: 'templates', label: 'Templates' },
];

export const SEARCH_SORT_OPTIONS = [
  { value: 'relevance', label: 'Best Relevance' },
  { value: 'recently_modified', label: 'Recently Modified' },
  { value: 'newest', label: 'Newest First' },
  { value: 'oldest', label: 'Oldest First' },
  { value: 'alphabetical', label: 'Alphabetical (A–Z)' },
];

const PLACEHOLDER_REGEX = /\{\{\s*([a-zA-Z][a-zA-Z0-9_]{0,63})\s*\}\}/g;

/**
 * Pure client-side helper to detect {{variable_name}} placeholders in subject + body.
 */
export function detectTemplateVariables(subject = '', bodyHtml = '') {
  const seen = new Set();
  const names = [];
  for (const text of [subject || '', bodyHtml || '']) {
    let match;
    const regex = new RegExp(PLACEHOLDER_REGEX.source, 'g');
    while ((match = regex.exec(text)) !== null) {
      const name = match[1];
      if (!seen.has(name)) {
        seen.add(name);
        names.push(name);
      }
      if (names.length >= 40) return names;
    }
  }
  return names;
}

export function formatVariableLabel(name = '') {
  const std = STANDARD_TEMPLATE_VARIABLES.find((v) => v.variable_name === name);
  if (std) return std.display_label;
  return String(name)
    .replace(/[-_]+/g, ' ')
    .trim()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

/**
 * Safe plain-text client preview helper (strictly non-eval single-pass substitution).
 * Authoritative HTML sanitization & rendering is always performed by the backend preview API.
 */
export function substitutePlainTextPreview(text = '', values = {}) {
  return String(text || '').replace(PLACEHOLDER_REGEX, (fullMatch, name) => {
    const val = values?.[name];
    if (val !== undefined && val !== null && String(val).trim() !== '') {
      return String(val).trim();
    }
    return fullMatch;
  });
}

export function formatRelativeOrShortDate(iso) {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '—';
    return d.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  } catch {
    return '—';
  }
}
