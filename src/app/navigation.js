import {
  Activity,
  BarChart3,
  Bell,
  BellRing,
  Bookmark,
  CalendarClock,
  CheckCheck,
  Cpu,
  CreditCard,
  FileEdit,
  FileText,
  FolderOpen,
  HelpCircle,
  History,
  Inbox,
  Languages,
  LayoutDashboard,
  LayoutTemplate,
  Link2,
  ListChecks,
  Mail,
  Maximize2,
  Mic,
  Minimize2,
  PenLine,
  RefreshCw,
  Reply,
  Search,
  Send,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Type,
  User,
  Wand2,
  Workflow,
} from 'lucide-react';

/**
 * Public marketing top-bar navigation links (4 concise single-line items).
 */
export const PUBLIC_NAV_LINKS = [
  { label: 'Features', to: '/features' },
  { label: 'Pricing', to: '/pricing' },
  { label: 'About', to: '/about' },
  { label: 'Contact', to: '/contact' },
];

/**
 * Authoritative grouped sidebar navigation configuration for /app/*.
 * Corresponds directly to the 20-phase MailGenius AI product roadmap.
 */
export const SIDEBAR_NAV_GROUPS = [
  {
    id: 'overview',
    label: 'Overview',
    items: [
      {
        id: 'dashboard',
        label: 'Dashboard',
        to: '/app/dashboard',
        icon: LayoutDashboard,
        description: 'Workspace overview, real account metrics, quick actions, and getting started.',
        plannedPhase: 'Phase 07',
        implemented: true,
      },
    ],
  },
  {
    id: 'email-workspace',
    label: 'Email Workspace',
    items: [
      {
        id: 'compose',
        label: 'Compose Email',
        to: '/app/email/compose',
        icon: FileEdit,
        description: 'Draft, structure, and format emails in the full workspace composer.',
        plannedPhase: 'Phase 08',
        implemented: true,
        layoutPattern: 'Full-Height Composer & Recipient Bar',
        capabilities: [
          'Rich-text and plain-text email composition with recipient chips',
          'Auto-saving workspace drafts with version snapshots',
          'Inline handoff to AI rewrite, grammar, and tone controls',
        ],
      },
      {
        id: 'inbox',
        label: 'Inbox',
        to: '/app/inbox',
        matchPrefix: '/app/inbox',
        icon: Inbox,
        description:
          'Read synchronized Gmail messages, threads, labels, and read-only drafts after granting Gmail permission.',
        plannedPhase: 'Phase 15',
        implemented: true,
        layoutPattern: 'Three-Pane Read-Only Gmail Mailbox',
        capabilities: [
          'Read-only synchronized Gmail inbox, conversation threads, and custom labels',
          'Selective initial sync, incremental history refresh, pause/resume, and local search/filters',
          'Sanitized message viewer with remote tracking images blocked and isolated read-only Gmail drafts',
        ],
      },
      {
        id: 'sent',
        label: 'Sent Emails',
        to: '/app/email/sent',
        matchPrefix: '/app/email/sent',
        icon: Send,
        description:
          'Review confirmed Gmail acceptance records, failed attempts, and uncertain send outcomes.',
        plannedPhase: 'Phase 16',
        implemented: true,
        layoutPattern: 'Two-Pane Sent History & Delivery Metadata',
        capabilities: [
          'Honest Gmail API acceptance timestamps, message IDs, and recipient records',
          'Idempotent send safeguards, safe read-only reconciliation, and sender-only BCC visibility',
          'Search, status filter, date range filter, and synced Gmail message linkage',
        ],
      },
      {
        id: 'drafts',
        label: 'Drafts',
        to: '/app/email/drafts',
        icon: FileText,
        description: 'Search, preview, edit, and organize local MailGenius AI email drafts.',
        plannedPhase: 'Phase 08',
        implemented: true,
        layoutPattern: 'Filterable Draft List & Quick Preview',
        capabilities: [
          'Filter drafts by status, updated time, and creation source',
          'Two-way synchronization with connected Gmail drafts',
          'Safe delete confirmation and quick resume in Compose',
        ],
      },
      {
        id: 'scheduled',
        label: 'Scheduled Emails',
        to: '/app/email/scheduled',
        icon: CalendarClock,
        description:
          'Queue emails for timezone-aware automated sending via the durable background worker.',
        plannedPhase: 'Phase 18',
        implemented: true,
        layoutPattern: 'Scheduled Queue Table & Controls',
        capabilities: [
          'Timezone-aware local scheduling persisted in UTC with strict DST validation',
          'Idempotent Phase 16 Gmail worker dispatch with bounded retry protection',
          'Edit, reschedule, reconcile, or cancel before the dispatch window',
        ],
      },
      {
        id: 'history',
        label: 'Email History',
        to: '/app/email/history',
        icon: History,
        description: 'Review saved drafts, AI-assisted emails, favorites, archive, trash, and versions.',
        plannedPhase: 'Phase 13',
        implemented: true,
        layoutPattern: 'Chronological Audit Table & Version Diff',
        capabilities: [
          'Searchable history of manual, template, and AI-assisted drafts',
          'Side-by-side version comparison and non-destructive revision restore',
          'Archive, favorite, duplicate, soft-delete Trash, and restore controls',
        ],
      },
      {
        id: 'search',
        label: 'Advanced Search',
        to: '/app/search',
        icon: Search,
        description: 'Search across drafts and templates with multi-word matching and structured filters.',
        plannedPhase: 'Phase 13',
        implemented: true,
        layoutPattern: 'Server-Side Search & Multi-Filter Results',
        capabilities: [
          'Case-insensitive multi-word search across subjects, bodies, recipients, and tags',
          'Filter by date range, category, status, favorites, AI activity, and source',
          'Sort by relevance, newest, oldest, recently modified, or alphabetical',
        ],
      },
    ],
  },
  {
    id: 'ai-tools',
    label: 'AI Tools',
    items: [
      {
        id: 'ai-status',
        label: 'AI Engine Status',
        to: '/app/ai/status',
        icon: Cpu,
        description:
          'Verify server-side Gemini API connectivity, active model configuration, and your personal AI usage.',
        plannedPhase: 'Phase 09',
        implemented: true,
      },
      {
        id: 'ai-generate',
        label: 'AI Email Generator',
        to: '/app/ai/generate',
        icon: PenLine,
        description:
          'Generate personalized, ready-to-edit email bodies from prompts, categories, context, and optional profile fields.',
        plannedPhase: 'Phase 10',
        implemented: true,
        layoutPattern: 'Prompt Controls, Personalization Preview & Multi-Variation Review',
        capabilities: [
          'Category-guided and natural-language email generation powered by server-side Gemini',
          'Explicit opt-in personalization controls with live payload preview',
          'Compare 1–3 variations and insert cleanly into Compose Email without overwriting subjects',
        ],
      },
      {
        id: 'ai-rewrite',
        label: 'Rewrite Email',
        to: '/app/ai/rewrite',
        icon: RefreshCw,
        description: 'Rephrase emails for clarity, professionalism, conciseness, or flow with side-by-side comparison.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Dual-Pane Original / Rewritten Comparison',
        capabilities: [
          '11 rewrite objectives plus custom rewrite instructions powered by server-side Gemini',
          'Preserve factual meaning, names, dates, and amounts while improving flow',
          'Compare side-by-side and apply cleanly back to Compose Email',
        ],
      },
      {
        id: 'ai-grammar',
        label: 'Grammar Checker',
        to: '/app/ai/grammar',
        icon: CheckCheck,
        description: 'Detect and correct grammar, spelling, punctuation, and clarity issues with clear explanations.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Side-by-Side Comparison & Correction Explanations',
        capabilities: [
          '4 precision modes: Grammar Only, Grammar + Punctuation, Grammar + Clarity, Complete Proofreading',
          'Honest correction summary and per-fix explanations without fabricating errors',
          'Copy or apply corrected text into Compose Email safely',
        ],
      },
      {
        id: 'ai-tone',
        label: 'Tone Adjuster',
        to: '/app/ai/tone',
        icon: Wand2,
        description: 'Shift message tone across 18 distinct presets and 3 intensity levels without changing facts.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Tone & Intensity Selector with Live Comparison Pane',
        capabilities: [
          '18 distinct tone presets from Professional and Diplomatic to Empathetic and Executive',
          'Subtle, Balanced, and Strong intensity controls',
          'Preserves key dates, names, amounts, and original intent',
        ],
      },
      {
        id: 'ai-shorten',
        label: 'Shorten Email',
        to: '/app/ai/shorten',
        icon: Minimize2,
        description: 'Condense wordy emails into concise, directly sendable messages while preserving key facts.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Shortening Target Controls & Side-by-Side Comparison',
        capabilities: [
          '5 shortening levels including 25%/50% shorter and Executive Summary Style',
          'Optional tone preservation and honest constraint disclosures',
          'Always outputs a sendable email rather than a third-person summary',
        ],
      },
      {
        id: 'ai-expand',
        label: 'Expand Email',
        to: '/app/ai/expand',
        icon: Maximize2,
        description: 'Expand brief notes into complete, natural emails without inventing dates or commitments.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Expansion Mode Controls & Side-by-Side Comparison',
        capabilities: [
          '6 expansion styles from Slightly Expand to Expand Into a Complete Email',
          'Strict anti-fabrication rules with missing-information callouts',
          'Clean comparison and editor handoff',
        ],
      },
      {
        id: 'ai-improve',
        label: 'Writing Improvement',
        to: '/app/ai/improve',
        icon: Sparkles,
        description: 'Improve professionalism, clarity, readability, language simplicity, and sentence structure.',
        plannedPhase: 'Phase 11',
        implemented: true,
        layoutPattern: 'Targeted Quality Actions & Side-by-Side Comparison',
        capabilities: [
          'Dedicated actions for Professionalism, Clarity, Readability, Simplify Language, and Sentence Structure',
          'Side-by-side metrics and itemized summary of changes',
          'Directly integrated with TipTap selection replacement in Compose Email',
        ],
      },
      {
        id: 'ai-smart-reply',
        label: 'Smart Reply',
        to: '/app/ai/smart-reply',
        icon: Reply,
        description: 'Generate 1–3 context-aware reply variations from supplied email content with Gemini.',
        plannedPhase: 'Phase 12',
        implemented: true,
        layoutPattern: 'Email Context + 1–3 Ranked Reply Variations',
        capabilities: [
          '14 reply objectives from Accept/Decline Invitation to Follow Up and Custom Response',
          'Optional sender/recipient personalization with live Gemini payload preview',
          'Edit inline, copy, regenerate, or insert directly into Compose Email',
        ],
      },
      {
        id: 'ai-summarize',
        label: 'Email Summarizer',
        to: '/app/ai/summarize',
        icon: ListChecks,
        description: 'Convert long emails into structured summaries, key points, dates, decisions, and action items.',
        plannedPhase: 'Phase 12',
        implemented: true,
        layoutPattern: 'Email Input + Structured Summary & Action Items',
        capabilities: [
          '6 summary formats and 4 summary lengths powered by server-side Gemini',
          'Extracts explicit dates, people, decisions, pending questions, and action items',
          'Copy summary or action items independently or open in Compose Email',
        ],
      },
      {
        id: 'ai-translate',
        label: 'Email Translator',
        to: '/app/ai/translate',
        icon: Languages,
        description: 'Translate emails across 20 languages with auto-detection while preserving facts and formatting.',
        plannedPhase: 'Phase 12',
        implemented: true,
        layoutPattern: 'Dual-Pane Side-by-Side Translator',
        capabilities: [
          '20 supported languages including Indic and RTL scripts plus automatic source detection',
          '5 translation modes (Natural, Formal, Professional, Simple, Literal) and language swap',
          'Side-by-side comparison and confirmation-gated Compose replacement',
        ],
      },
      {
        id: 'ai-subject',
        label: 'Subject Generator',
        to: '/app/ai/subject-generator',
        icon: Type,
        description: 'Generate 3–5 concise, content-grounded subject line suggestions matched to your email.',
        plannedPhase: 'Phase 12',
        implemented: true,
        layoutPattern: 'Email Body + Ranked Subject Suggestions',
        capabilities: [
          '10 communication categories with 3–5 honest, non-clickbait subject options',
          'Mobile inbox character-length visibility and relevance explanations',
          'Apply directly to Compose Email subject with replace confirmation',
        ],
      },
    ],
  },
  {
    id: 'productivity',
    label: 'Productivity',
    items: [
      {
        id: 'templates',
        label: 'Email Templates',
        to: '/app/templates',
        icon: LayoutTemplate,
        description: 'Create and reuse email templates with dynamic {{variables}} across 29 categories.',
        plannedPhase: 'Phase 13',
        implemented: true,
        layoutPattern: 'Filterable Template Catalog Grid',
        matchExact: true,
        children: [
          {
            id: 'template-categories',
            label: 'Template Categories',
            to: '/app/templates/categories',
            description: 'Explore templates grouped across Professional, Academic, Career, Personal, Customer, and Custom.',
            plannedPhase: 'Phase 13',
            implemented: true,
          },
        ],
        capabilities: [
          'Full CRUD templates across 29 categories with tags, favorites, and archive',
          'Safe {{placeholder}} variable detection, validation, and preview',
          'Insert at cursor or replace directly inside Compose Email',
        ],
      },
      {
        id: 'saved-templates',
        label: 'Saved Templates',
        to: '/app/templates/saved',
        icon: Bookmark,
        description: 'Organize and reuse your favorite and bookmarked email templates.',
        plannedPhase: 'Phase 13',
        implemented: true,
        layoutPattern: 'Personal Library Grid & Template Editor',
        capabilities: [
          'Save any composed draft as a reusable parameterized template',
          'Tag and filter personal templates by category or favorite status',
          'Launch directly into Compose Email with variable substitution',
        ],
      },
      {
        id: 'documents',
        label: 'Document AI',
        to: '/app/document-ai',
        matchPrefix: '/app/document',
        icon: FolderOpen,
        description:
          'Upload PDF, DOCX, TXT, CSV, and XLSX documents for extraction, summarization, grounded Q&A, structured extraction, and comparison.',
        plannedPhase: 'Phase 17',
        implemented: true,
        layoutPattern: 'Private Document Library & Multi-Tab Intelligence Viewer',
        children: [
          {
            id: 'resume-ai',
            label: 'Resume AI',
            to: '/app/resume-ai',
            matchPrefix: '/app/resume-ai',
            description:
              'Parse resumes, review ATS-oriented estimate scores, match job descriptions, compare versions, and export reports.',
            plannedPhase: 'Phase 17',
            implemented: true,
          },
        ],
        capabilities: [
          'Validated PDF, DOCX, TXT, CSV, and XLSX uploads with private UUID storage',
          'Honest OCR boundary for scanned PDFs, 6 summary styles, and grounded Q&A with citations',
          'Structured data extraction, custom user fields, and non-legal two-document comparison',
        ],
      },
      {
        id: 'voice',
        label: 'Voice-to-Email',
        to: '/app/voice-email',
        matchPrefix: '/app/voice',
        icon: Mic,
        description:
          'Dictate voice notes across 12 languages, edit transcripts, and generate email drafts for review in Compose.',
        plannedPhase: 'Phase 17',
        implemented: true,
        layoutPattern: 'Browser Speech Capture, Editable Transcript & Draft Handoff',
        capabilities: [
          'Browser-native Web Speech API capture with explicit permission and privacy disclosure',
          'Manual transcript editing fallback, RTL support, and optional server audio transcription',
          'Structured email generation with safe handoff to Compose (never auto-sends)',
        ],
      },
      {
        id: 'follow-ups',
        label: 'Follow-ups',
        to: '/app/follow-ups',
        icon: BellRing,
        description: 'Track follow-up reminders for important conversations awaiting a reply.',
        plannedPhase: 'Phase 18',
        implemented: true,
        layoutPattern: 'Follow-up Queue & Reminder Rules',
        capabilities: [
          'Set gentle reminder intervals after sent outreach or synced Gmail threads',
          'Draft truthful AI follow-up suggestions with one click (never auto-sends)',
          'Snooze preserving original due time, complete, or schedule via Compose',
        ],
      },
      {
        id: 'automation',
        label: 'Automation',
        to: '/app/automation',
        matchPrefix: '/app/automation',
        icon: Workflow,
        description: 'Build safe, review-first email workflows and scheduled sequences.',
        plannedPhase: 'Phase 18',
        implemented: true,
        layoutPattern: 'Rule Builder & Execution History',
        capabilities: [
          'Define schema-validated trigger-based follow-up and drafting rules',
          'Mandatory explicit send approval locked to snapshot hash before outbound queuing',
          'Inspect execution logs, loop prevention, and pause workflows anytime',
        ],
      },
    ],
  },
  {
    id: 'integrations',
    label: 'Integrations',
    items: [
      {
        id: 'gmail-accounts',
        label: 'Gmail Accounts',
        to: '/app/integrations/gmail',
        icon: Mail,
        description: 'Connect and manage your verified Google account via OAuth 2.0.',
        plannedPhase: 'Phase 14',
        implemented: true,
        layoutPattern: 'OAuth Account Manager & Connection Health',
        capabilities: [
          'Server-side Google OAuth 2.0 authorization with encrypted refresh token storage',
          'Least-privilege identity linking (openid, email, profile) with explicit verification',
          'Safe reauthorization, account switching, and instant disconnect controls',
        ],
      },
      {
        id: 'connected-apps',
        label: 'Connected Applications',
        to: '/app/integrations/apps',
        icon: Link2,
        description: 'Manage authorized external accounts and granted permissions.',
        plannedPhase: 'Phase 14',
        implemented: true,
        layoutPattern: 'Connected Accounts & Permission Audit',
        capabilities: [
          'Central view of connected accounts and granted OAuth scopes',
          'Verify live connection health and inspect last verification timestamps',
          'Revoke access and disconnect safely without affecting drafts or templates',
        ],
      },
    ],
  },
  {
    id: 'insights',
    label: 'Insights',
    items: [
      {
        id: 'analytics',
        label: 'Analytics',
        to: '/app/analytics',
        icon: BarChart3,
        description: 'View verified workspace usage trends and communication insights.',
        plannedPhase: 'Phase 19',
        implemented: true,
        layoutPattern: 'KPI Strip & Verified Usage Charts',
        matchExact: true,
        capabilities: [
          'Verified counts of generated drafts, edits, translations, and sent emails',
          'Module-level activity breakdown backed strictly by database records',
          'Privacy-respecting reporting without invasive tracking pixels',
        ],
      },
      {
        id: 'usage-statistics',
        label: 'Usage Statistics',
        to: '/app/analytics/usage',
        icon: Activity,
        description: 'Inspect monthly AI quota consumption, active modules, and export logs.',
        plannedPhase: 'Phase 19',
        implemented: true,
        layoutPattern: 'Quota Breakdown & Export Table',
        capabilities: [
          'Transparent monthly generation and document processing allowances',
          'Account activity log summaries and CSV usage exports',
          'Honest usage alerts respecting your Phase 6 notification preferences',
        ],
      },
    ],
  },
  {
    id: 'account',
    label: 'Account',
    items: [
      {
        id: 'profile',
        label: 'My Profile',
        to: '/app/profile',
        icon: User,
        description: 'View and manage your profile, private avatar, bio, and professional details.',
        plannedPhase: 'Phase 06',
        implemented: true,
      },
      {
        id: 'billing',
        label: 'Billing & Plans',
        to: '/app/billing',
        matchPrefix: '/app/billing',
        icon: CreditCard,
        description: 'Manage your subscription plan, real-time quotas, and verified billing invoices.',
        plannedPhase: 'Phase 19',
        implemented: true,
        children: [
          {
            id: 'plans',
            label: 'Subscription Plans',
            to: '/app/plans',
            description: 'Compare configurable workspace plans and feature entitlements.',
            plannedPhase: 'Phase 19',
            implemented: true,
          },
        ],
      },
      {
        id: 'notifications',
        label: 'Notifications',
        to: '/app/notifications',
        icon: Bell,
        description: 'Review security alerts, billing notices, scheduled sends, and follow-up reminders.',
        plannedPhase: 'Phase 19',
        implemented: true,
      },
      {
        id: 'preferences',
        label: 'Preferences',
        to: '/app/preferences',
        icon: SlidersHorizontal,
        description: 'Manage AI writing defaults, display theme, locale, and notification settings.',
        plannedPhase: 'Phase 06',
        implemented: true,
      },
      {
        id: 'settings',
        label: 'Settings',
        to: '/app/settings/account',
        matchPrefix: '/app/settings',
        icon: Settings,
        description: 'Manage account identity, email verification, security, and privacy data.',
        plannedPhase: 'Phase 06',
        implemented: true,
      },
      {
        id: 'help',
        label: 'Help & Support',
        to: '/app/help',
        icon: HelpCircle,
        description: 'Explore workspace documentation, keyboard shortcuts, and support resources.',
        plannedPhase: 'Phase 07',
        implemented: true,
      },
    ],
  },
];

/**
 * Flattened array of all application sidebar items (including nested children) for lookup & search.
 */
export const ALL_APP_ROUTES = SIDEBAR_NAV_GROUPS.flatMap((group) =>
  group.items.flatMap((item) => {
    const parentEntry = {
      ...item,
      groupId: group.id,
      groupLabel: group.label,
    };
    const childEntries = (item.children || []).map((child) => ({
      ...child,
      icon: child.icon || item.icon,
      groupId: group.id,
      groupLabel: group.label,
      parentLabel: item.label,
      parentTo: item.to,
    }));
    return [parentEntry, ...childEntries];
  }),
);

/**
 * Lookup map keyed by route pathname (e.g. '/app/ai/generate').
 */
export const APP_ROUTE_BY_PATH = Object.fromEntries(
  ALL_APP_ROUTES.map((item) => [item.to, item]),
);

const EXTRA_BREADCRUMBS = {
  '/app/onboarding': [{ label: 'Account', to: '/app/profile' }, { label: 'Onboarding' }],
  '/app/profile/edit': [
    { label: 'Account' },
    { label: 'My Profile', to: '/app/profile' },
    { label: 'Edit Profile' },
  ],
  '/app/settings/account': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Account' },
  ],
  '/app/settings/writing': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'AI Writing' },
  ],
  '/app/settings/application': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Application' },
  ],
  '/app/settings/notifications': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Notifications' },
  ],
  '/app/settings/connected-accounts': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Connected Accounts' },
  ],
  '/app/settings/security': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Security' },
  ],
  '/app/settings/privacy': [
    { label: 'Account' },
    { label: 'Settings', to: '/app/settings/account' },
    { label: 'Privacy & Data' },
  ],
  '/app/subscription': [{ label: 'Account' }, { label: 'Billing & Subscription' }],
  '/app/billing': [{ label: 'Account' }, { label: 'Billing & Subscription' }],
  '/app/plans': [
    { label: 'Account' },
    { label: 'Billing & Subscription', to: '/app/billing' },
    { label: 'Plans' },
  ],
  '/app/notifications': [{ label: 'Account' }, { label: 'Notifications' }],
  '/admin': [{ label: 'Platform Admin' }],
  '/app/access-denied': [{ label: 'Workspace', to: '/app/dashboard' }, { label: 'Access Denied' }],
  '/app/templates/create': [
    { label: 'Productivity' },
    { label: 'Email Templates', to: '/app/templates' },
    { label: 'Create Template' },
  ],
  '/app/inbox/drafts': [
    { label: 'Email Workspace' },
    { label: 'Inbox', to: '/app/inbox' },
    { label: 'Gmail Drafts (Read-Only)' },
  ],
  '/app/inbox/sync': [
    { label: 'Email Workspace' },
    { label: 'Inbox', to: '/app/inbox' },
    { label: 'Synchronization Settings' },
  ],
  '/app/documents': [{ label: 'Productivity' }, { label: 'Document AI' }],
  '/app/voice': [{ label: 'Productivity' }, { label: 'Voice-to-Email' }],
  '/app/resume-ai/upload': [
    { label: 'Productivity' },
    { label: 'Resume AI', to: '/app/resume-ai' },
    { label: 'Upload Resume' },
  ],
  '/app/scheduled': [{ label: 'Email Workspace' }, { label: 'Scheduled Emails' }],
  '/app/automations': [{ label: 'Productivity' }, { label: 'Automation' }],
};

/**
 * Resolve clean semantic breadcrumbs for any /app/* pathname.
 */
export function getBreadcrumbsForPath(pathname = '') {
  const normalized = pathname.replace(/\/+$/, '') || '/app/dashboard';
  if (EXTRA_BREADCRUMBS[normalized]) {
    return EXTRA_BREADCRUMBS[normalized];
  }
  if (/^\/app\/templates\/[^/]+\/edit$/.test(normalized)) {
    return [
      { label: 'Productivity' },
      { label: 'Email Templates', to: '/app/templates' },
      { label: 'Edit Template' },
    ];
  }
  if (/^\/app\/history\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Email History', to: '/app/email/history' },
      { label: 'Details' },
    ];
  }
  if (/^\/app\/email\/sent\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Sent Emails', to: '/app/email/sent' },
      { label: 'Send Record' },
    ];
  }
  if (/^\/app\/email\/drafts\/[^/]+\/versions$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Email History', to: '/app/email/history' },
      { label: 'Draft Versions' },
    ];
  }
  if (/^\/app\/inbox\/labels\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Inbox', to: '/app/inbox' },
      { label: 'Label' },
    ];
  }
  if (/^\/app\/inbox\/threads\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Inbox', to: '/app/inbox' },
      { label: 'Conversation Thread' },
    ];
  }
  if (/^\/app\/inbox\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Email Workspace' },
      { label: 'Inbox', to: '/app/inbox' },
      { label: 'Message' },
    ];
  }
  if (/^\/app\/resume-ai\/[^/]+\/analysis$/.test(normalized)) {
    return [
      { label: 'Productivity' },
      { label: 'Resume AI', to: '/app/resume-ai' },
      { label: 'Analysis & Scores' },
    ];
  }
  if (/^\/app\/resume-ai\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Productivity' },
      { label: 'Resume AI', to: '/app/resume-ai' },
      { label: 'Resume Details' },
    ];
  }
  if (/^\/app\/document-ai\/[^/]+\/chat$/.test(normalized)) {
    return [
      { label: 'Productivity' },
      { label: 'Document AI', to: '/app/document-ai' },
      { label: 'Grounded Q&A' },
    ];
  }
  if (/^\/app\/document-ai\/[^/]+$/.test(normalized)) {
    return [
      { label: 'Productivity' },
      { label: 'Document AI', to: '/app/document-ai' },
      { label: 'Document Viewer' },
    ];
  }
  const route = APP_ROUTE_BY_PATH[normalized];
  if (!route) {
    return [{ label: 'Workspace', to: '/app/dashboard' }];
  }
  if (route.parentLabel && route.parentTo) {
    return [
      { label: route.groupLabel },
      { label: route.parentLabel, to: route.parentTo },
      { label: route.label },
    ];
  }
  return [{ label: route.groupLabel }, { label: route.label }];
}

/**
 * Auth route descriptors for centralized routing & quick search.
 */
export const AUTH_ROUTES_META = {
  register: {
    path: '/register',
    title: 'Create account',
    subtitle: 'Register a new account and verify ownership with a 6-digit email OTP.',
    phase: 'Phase 05',
    implemented: true,
  },
  login: {
    path: '/login',
    title: 'Sign in',
    subtitle: 'Sign in using your verified email address and password.',
    phase: 'Phase 05',
    implemented: true,
  },
  'verify-email': {
    path: '/verify-email',
    title: 'Verify your email',
    subtitle: 'Confirm your email address using the one-time 6-digit verification code.',
    phase: 'Phase 05',
    implemented: true,
  },
  'forgot-password': {
    path: '/forgot-password',
    title: 'Forgot password',
    subtitle: 'Request a time-limited password reset code by email.',
    phase: 'Phase 05',
    implemented: true,
  },
  'reset-password': {
    path: '/reset-password',
    title: 'Reset password',
    subtitle: 'Set a new password using your verified recovery code.',
    phase: 'Phase 05',
    implemented: true,
  },
};
