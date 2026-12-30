/**
 * Phase 11 Email Writing Improvement Toolkit option catalogs & bounds.
 * Mirrors backend/apps/ai_engine/constants.py deterministically.
 */

export const WRITING_MIN_TEXT_CHARS = 5;
export const WRITING_MAX_TEXT_CHARS = 12000;
export const WRITING_MAX_INSTRUCTIONS_CHARS = 1500;

export const WRITING_TOOLS = [
  {
    id: 'rewrite',
    label: 'Rewrite Email',
    shortLabel: 'Rewrite',
    route: '/app/ai/rewrite',
    actionLabel: 'Rewrite Email',
    description:
      'Rephrase an email for clarity, professionalism, conciseness, or flow while preserving every fact.',
  },
  {
    id: 'grammar',
    label: 'Grammar Checker',
    shortLabel: 'Grammar',
    route: '/app/ai/grammar',
    actionLabel: 'Check Grammar',
    description:
      'Fix spelling, grammar, punctuation, tense, and sentence structure with clear correction explanations.',
  },
  {
    id: 'tone',
    label: 'Tone Adjuster',
    shortLabel: 'Tone',
    route: '/app/ai/tone',
    actionLabel: 'Adjust Tone',
    description:
      'Shift your email across 18 distinct tones and 3 intensity levels without changing your underlying meaning.',
  },
  {
    id: 'shorten',
    label: 'Shorten Email',
    shortLabel: 'Shorten',
    route: '/app/ai/shorten',
    actionLabel: 'Shorten Email',
    description:
      'Tighten wordy drafts into concise, sendable emails while keeping essential dates, names, amounts, and requests.',
  },
  {
    id: 'expand',
    label: 'Expand Email',
    shortLabel: 'Expand',
    route: '/app/ai/expand',
    actionLabel: 'Expand Email',
    description:
      'Develop brief notes into fuller, clearer emails naturally without inventing facts, dates, or commitments.',
  },
  {
    id: 'improve',
    label: 'Writing Improvement',
    shortLabel: 'Improve',
    route: '/app/ai/improve',
    actionLabel: 'Improve Writing',
    description:
      'Upgrade professionalism, clarity, readability, language simplicity, or sentence structure in one click.',
  },
];

export const WRITING_TOOL_MAP = Object.fromEntries(WRITING_TOOLS.map((tool) => [tool.id, tool]));

export const REWRITE_OBJECTIVES = [
  {
    id: 'professional',
    label: 'Make it more professional',
    description: 'Polished, workplace-ready wording preserving all facts.',
  },
  {
    id: 'natural',
    label: 'Make it more natural',
    description: 'Smooth, genuine human phrasing without stiffness.',
  },
  {
    id: 'clearer',
    label: 'Make it clearer',
    description: 'Eliminate ambiguity and clarify requests.',
  },
  {
    id: 'concise',
    label: 'Make it more concise',
    description: 'Cut repetition while keeping key details intact.',
  },
  {
    id: 'polite',
    label: 'Make it more polite',
    description: 'Courteous, appreciative, respectful phrasing.',
  },
  {
    id: 'confident',
    label: 'Make it more confident',
    description: 'Assured, constructive phrasing without hesitation.',
  },
  {
    id: 'formal',
    label: 'Make it more formal',
    description: 'Elevated register suited for formal correspondence.',
  },
  {
    id: 'friendly',
    label: 'Make it more friendly',
    description: 'Warm, approachable, conversational wording.',
  },
  {
    id: 'sentence_flow',
    label: 'Improve sentence flow',
    description: 'Smoother transitions and better paragraph rhythm.',
  },
  {
    id: 'readability',
    label: 'Improve overall readability',
    description: 'Cleaner structure that is effortless to scan.',
  },
  {
    id: 'custom',
    label: 'Custom rewrite instructions',
    description: 'Follow your specific custom instructions below.',
  },
];

export const GRAMMAR_MODES = [
  {
    id: 'grammar_only',
    label: 'Grammar Only',
    description: 'Fix grammar, spelling, capitalization, and tense without changing your style.',
  },
  {
    id: 'grammar_punctuation',
    label: 'Grammar + Punctuation',
    description: 'Fix grammar, spelling, and punctuation errors while preserving your voice.',
  },
  {
    id: 'grammar_clarity',
    label: 'Grammar + Clarity',
    description: 'Fix mistakes and gently clarify confusing or ambiguous sentences.',
  },
  {
    id: 'complete_proofreading',
    label: 'Complete Proofreading',
    description: 'Full proofreading for grammar, spelling, punctuation, word usage, and structure.',
  },
];

export const TONE_PRESETS = [
  { id: 'professional', label: 'Professional', hint: 'Polished & workplace-ready' },
  { id: 'formal', label: 'Formal', hint: 'Elevated & institutional' },
  { id: 'friendly', label: 'Friendly', hint: 'Warm & approachable' },
  { id: 'casual', label: 'Casual', hint: 'Relaxed & peer-to-peer' },
  { id: 'polite', label: 'Polite', hint: 'Courteous & gracious' },
  { id: 'confident', label: 'Confident', hint: 'Assured & poised' },
  { id: 'persuasive', label: 'Persuasive', hint: 'Compelling & benefit-focused' },
  { id: 'assertive', label: 'Assertive', hint: 'Firm & clear, never rude' },
  { id: 'diplomatic', label: 'Diplomatic', hint: 'Tactful & balanced' },
  { id: 'empathetic', label: 'Empathetic', hint: 'Understanding & supportive' },
  { id: 'apologetic', label: 'Apologetic', hint: 'Sincere & accountable' },
  { id: 'appreciative', label: 'Appreciative', hint: 'Grateful & warm' },
  { id: 'enthusiastic', label: 'Enthusiastic', hint: 'Upbeat & energized' },
  { id: 'direct', label: 'Direct', hint: 'Crisp & straight to the point' },
  { id: 'academic', label: 'Academic', hint: 'Scholarly & objective' },
  { id: 'business', label: 'Business', hint: 'Commercial & action-oriented' },
  { id: 'customer_support', label: 'Customer Support', hint: 'Helpful & reassuring' },
  { id: 'executive', label: 'Executive', hint: 'High-signal & strategic' },
];

export const TONE_INTENSITIES = [
  { id: 'subtle', label: 'Subtle', description: 'Light phrasing adjustments close to original.' },
  { id: 'balanced', label: 'Balanced', description: 'Clear, natural shift into target tone.' },
  { id: 'strong', label: 'Strong', description: 'Full commitment to target tone and cadence.' },
];

export const SHORTEN_MODES = [
  { id: 'slightly_shorter', label: 'Slightly Shorter', description: 'Trim ~10–15% filler while keeping full structure.' },
  { id: 'shorter_25', label: '25% Shorter', description: 'Tighten sentences and remove repetition.' },
  { id: 'shorter_50', label: '50% Shorter', description: 'Cut length roughly in half while protecting key facts.' },
  { id: 'very_concise', label: 'Very Concise', description: 'Leanest complete, sendable email possible.' },
  { id: 'executive_summary', label: 'Executive Summary Style', description: 'Lead with bottom line and crisp points.' },
];

export const EXPAND_MODES = [
  { id: 'slightly_expand', label: 'Slightly Expand', description: 'Smooth transitions and complete phrasing.' },
  { id: 'more_explanation', label: 'Add More Explanation', description: 'Clarify rationale using only supplied facts.' },
  { id: 'professional_details', label: 'Add Professional Details', description: 'Add courteous structure and next-step framing.' },
  { id: 'improve_context', label: 'Improve Context', description: 'Connect ideas cleanly so relevance is clear.' },
  { id: 'more_descriptive', label: 'Make It More Descriptive', description: 'Richer, clearer phrasing without inventing facts.' },
  { id: 'complete_email', label: 'Expand Into a Complete Email', description: 'Turn short notes into a complete email body.' },
];

export const WRITING_IMPROVE_ACTIONS = [
  {
    id: 'improve_professionalism',
    label: 'Improve Professionalism',
    description: 'Upgrade into polished, workplace-appropriate language.',
  },
  {
    id: 'improve_clarity',
    label: 'Improve Clarity',
    description: 'Rewrite confusing sentences into clear, direct language.',
  },
  {
    id: 'improve_readability',
    label: 'Improve Readability',
    description: 'Improve sentence flow and paragraph readability.',
  },
  {
    id: 'simplify_language',
    label: 'Simplify Language',
    description: 'Replace dense jargon with plain, natural wording.',
  },
  {
    id: 'improve_sentence_structure',
    label: 'Improve Sentence Structure',
    description: 'Fix run-ons, fragments, and awkward sentence construction.',
  },
];

export const OPERATION_LABELS = {
  rewrite: 'Rewrite',
  grammar: 'Grammar',
  tone: 'Tone',
  shorten: 'Shorten',
  expand: 'Expand',
  improve_professionalism: 'Professionalism',
  improve_clarity: 'Clarity',
  improve_readability: 'Readability',
  simplify_language: 'Simplify',
  improve_sentence_structure: 'Sentence Structure',
};
