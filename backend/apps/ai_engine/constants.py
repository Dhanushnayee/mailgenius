"""Pure-Python constants, enums, and model guardrails for the AI engine."""

from enum import Enum


class AIProviderName(str, Enum):
    """Supported AI provider identifiers."""

    GEMINI = "gemini"

    @classmethod
    def choices(cls):
        return [(item.value, item.name.replace("_", " ").title()) for item in cls]


class AIFeatureCategory(str, Enum):
    """Logical AI feature categories tracked for usage, auditing, and quotas."""

    CONNECTIVITY_TEST = "connectivity_test"
    CORE_GENERATION = "core_generation"
    # Reserved future-phase categories (Phases 10-17) for registry/tracking extensibility
    EMAIL_GENERATION = "email_generation"
    EMAIL_REWRITE = "email_rewrite"
    GRAMMAR_CHECK = "grammar_check"
    TONE_CHANGE = "tone_change"
    EMAIL_SHORTEN = "email_shorten"
    EMAIL_EXPAND = "email_expand"
    WRITING_IMPROVE = "writing_improve"
    SMART_REPLY = "smart_reply"
    EMAIL_SUMMARIZE = "email_summarize"
    EMAIL_TRANSLATE = "email_translate"
    SUBJECT_GENERATION = "subject_generation"
    DOCUMENT_AI = "document_ai"
    VOICE_AI = "voice_ai"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


class AIRequestStatus(str, Enum):
    """Lifecycle states of a logical AI request record."""

    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    RATE_LIMITED = "rate_limited"
    QUOTA_EXCEEDED = "quota_exceeded"
    VALIDATION_ERROR = "validation_error"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


class AIErrorCode(str, Enum):
    """Safe, structured error codes returned by AI services and endpoints."""

    NOT_CONFIGURED = "ai_not_configured"
    DISABLED = "ai_engine_disabled"
    INVALID_CONFIGURATION = "ai_invalid_configuration"
    DEPRECATED_MODEL = "ai_deprecated_model"
    AUTHENTICATION_FAILED = "ai_authentication_failed"
    RATE_LIMITED = "ai_rate_limited"
    QUOTA_EXCEEDED = "ai_quota_exceeded"
    USAGE_LIMIT_EXCEEDED = "ai_usage_limit_exceeded"
    MODEL_UNAVAILABLE = "ai_model_unavailable"
    TIMEOUT = "ai_timeout"
    NETWORK_ERROR = "ai_network_error"
    INVALID_INPUT = "ai_invalid_input"
    INVALID_RESPONSE = "ai_invalid_response"
    EMPTY_RESPONSE = "ai_empty_response"
    PROVIDER_ERROR = "ai_provider_error"


# Model configuration policy aligned with official Google Gen AI guidance.
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GEMINI_TRANSCRIBE_MODEL = "gemini-3.5-transcribe"
GEMINI_4_SERIES_PREFIX = "gemini-4-"

RECOMMENDED_GEMINI_MODELS = (
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-argon",
    "gemini-4-carbon",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
)

RECOMMENDED_GEMINI_TRANSCRIBE_MODELS = (
    "gemini-3.5-transcribe",
)

# Deprecated / retired Gemini models that must never be silently used.
DEPRECATED_GEMINI_MODELS = frozenset(
    {
        "gemini-pro",
        "gemini-pro-vision",
        "gemini-1.0-pro",
        "gemini-1.5-pro",
        "gemini-1.5-pro-latest",
        "gemini-1.5-pro-001",
        "gemini-1.5-pro-002",
        "gemini-1.5-flash",
        "gemini-1.5-flash-latest",
        "gemini-1.5-flash-001",
        "gemini-1.5-flash-002",
        "gemini-1.5-flash-8b",
        "gemini-2.0-flash",
        "gemini-2.0-flash-001",
        "gemini-2.0-flash-exp",
        "gemini-2.0-flash-lite",
        "gemini-2.0-flash-thinking",
        "gemini-2.0-flash-thinking-exp",
        "gemini-2.0-pro",
        "gemini-2.0-pro-exp",
    }
)

DEPRECATED_GEMINI_MODEL_PREFIXES = (
    "gemini-1.0-",
    "gemini-1.5-",
    "gemini-2.0-",
)

# Obvious placeholder strings that must be treated as unconfigured rather than valid keys.
PLACEHOLDER_API_KEYS = frozenset(
    {
        "",
        "my_gemini_api_key",
        "your_gemini_api_key",
        "your-gemini-api-key",
        "changeme",
        "replace_me",
        "replace-me",
        "test",
        "dummy",
        "placeholder",
        "none",
        "null",
    }
)


def is_deprecated_gemini_model(model_name):
    """Return True if the requested Gemini model is deprecated or retired."""
    normalized = (model_name or "").strip().lower()
    if not normalized:
        return False
    if normalized in DEPRECATED_GEMINI_MODELS:
        return True
    return any(normalized.startswith(prefix) for prefix in DEPRECATED_GEMINI_MODEL_PREFIXES)


def is_gemini_4_series_model(model_name):
    """Return True for Gemini 4 series models where legacy sampling args must be omitted."""
    normalized = (model_name or "").strip().lower()
    return normalized.startswith(GEMINI_4_SERIES_PREFIX)


def is_placeholder_api_key(api_key):
    """Return True when an API key value is blank or an obvious placeholder."""
    normalized = (api_key or "").strip()
    if not normalized:
        return True
    if normalized.lower() in PLACEHOLDER_API_KEYS:
        return True
    if normalized.startswith("<") and normalized.endswith(">"):
        return True
    return False


# ---------------------------------------------------------------------------
# Phase 10 — AI Email Generation & Personalization constants
# ---------------------------------------------------------------------------


class EmailCategoryGroup(str, Enum):
    """Top-level groupings for predefined Phase 10 email generation categories."""

    GENERAL = "general"
    PROFESSIONAL = "professional"
    ACADEMIC = "academic"
    CAREER = "career"
    PERSONAL = "personal"
    CUSTOMER_COMMUNICATION = "customer_communication"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


class CommunicationStyle(str, Enum):
    """Supported communication styles guiding Phase 10 email generation."""

    PROFESSIONAL = "professional"
    FORMAL = "formal"
    INFORMAL = "informal"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


EMAIL_GENERATION_CATEGORIES = (
    # General natural-language mode
    {
        "id": "general",
        "group": EmailCategoryGroup.GENERAL.value,
        "label": "General Email",
        "guidance": "Write a clear, purposeful email directly following the user's natural-language goal.",
    },
    # Professional (6)
    {
        "id": "business_inquiry",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Business Inquiry",
        "guidance": "Frame a concise, credible business inquiry with clear context and concrete next-step questions.",
    },
    {
        "id": "meeting_request",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Meeting Request",
        "guidance": "Propose a meeting clearly stating its objective, relevance to the recipient, and scheduling flexibility.",
    },
    {
        "id": "client_communication",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Client Communication",
        "guidance": "Communicate clearly, proactively, and respectfully with a client while highlighting actionable items.",
    },
    {
        "id": "project_update",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Project Update",
        "guidance": "Summarize progress, current status, blockers, and upcoming milestones concisely.",
    },
    {
        "id": "business_proposal",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Business Proposal",
        "guidance": "Present the value proposition, key points, and recommended next step persuasively without fabricating metrics.",
    },
    {
        "id": "partnership_request",
        "group": EmailCategoryGroup.PROFESSIONAL.value,
        "label": "Partnership Request",
        "guidance": "Outline mutual alignment and propose an introductory conversation for a potential partnership.",
    },
    # Academic (6)
    {
        "id": "professor_communication",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "Professor Communication",
        "guidance": "Address the professor respectfully with clear academic context and a direct, well-structured request.",
    },
    {
        "id": "assignment_clarification",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "Assignment Clarification",
        "guidance": "Ask specific, thoughtful questions about assignment requirements while showing prior effort.",
    },
    {
        "id": "leave_request",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "Leave Request",
        "guidance": "Politely state the absence dates, brief reason if provided, and plan for keeping up with responsibilities.",
    },
    {
        "id": "internship_request",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "Internship Request",
        "guidance": "Express genuine interest in an academic or research internship using only the sender's stated background.",
    },
    {
        "id": "recommendation_request",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "Recommendation Request",
        "guidance": "Politely request a letter of recommendation, noting context, deadline if provided, and readiness to share details.",
    },
    {
        "id": "college_admin_communication",
        "group": EmailCategoryGroup.ACADEMIC.value,
        "label": "College Administration Communication",
        "guidance": "Communicate clearly and formally with administrative staff, stating the request and any reference details provided.",
    },
    # Career (6)
    {
        "id": "job_application",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Job Application",
        "guidance": "Introduce candidacy concisely for the specified role using only facts explicitly supplied by the user.",
    },
    {
        "id": "internship_application",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Internship Application",
        "guidance": "Highlight enthusiasm, availability, and supplied qualifications for the internship opportunity.",
    },
    {
        "id": "recruiter_outreach",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Recruiter Outreach",
        "guidance": "Write a brief, direct message to a recruiter expressing interest and inviting a brief conversation.",
    },
    {
        "id": "interview_follow_up",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Interview Follow-Up",
        "guidance": "Thank the interviewer sincerely, reinforce interest referencing only provided discussion points, and note next steps.",
    },
    {
        "id": "referral_request",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Referral Request",
        "guidance": "Politely ask for a referral without pressure, clearly noting the target role and supplied relevance.",
    },
    {
        "id": "resume_submission",
        "group": EmailCategoryGroup.CAREER.value,
        "label": "Resume Submission Email",
        "guidance": "Write a clean cover note accompanying a resume submission without inventing attachment names or experience.",
    },
    # Personal (5)
    {
        "id": "invitation",
        "group": EmailCategoryGroup.PERSONAL.value,
        "label": "Invitation",
        "guidance": "Extend a warm, clear invitation including any provided event details and a friendly RSVP prompt.",
    },
    {
        "id": "thank_you",
        "group": EmailCategoryGroup.PERSONAL.value,
        "label": "Thank-You Email",
        "guidance": "Express genuine, specific appreciation referencing only the context supplied by the sender.",
    },
    {
        "id": "apology",
        "group": EmailCategoryGroup.PERSONAL.value,
        "label": "Apology",
        "guidance": "Offer a sincere, accountable apology without excuses and note any supplied next steps.",
    },
    {
        "id": "general_request",
        "group": EmailCategoryGroup.PERSONAL.value,
        "label": "General Request",
        "guidance": "Make a courteous, easy-to-answer personal request with concise context.",
    },
    {
        "id": "personal_update",
        "group": EmailCategoryGroup.PERSONAL.value,
        "label": "Personal Update",
        "guidance": "Share a warm, natural personal update based strictly on the provided details.",
    },
    # Customer communication (5)
    {
        "id": "customer_inquiry",
        "group": EmailCategoryGroup.CUSTOMER_COMMUNICATION.value,
        "label": "Customer Inquiry",
        "guidance": "Ask clear questions about a product, order, or service including only supplied reference details.",
    },
    {
        "id": "service_request",
        "group": EmailCategoryGroup.CUSTOMER_COMMUNICATION.value,
        "label": "Service Request",
        "guidance": "Clearly specify the requested service action, timeline if given, and relevant context.",
    },
    {
        "id": "complaint_response",
        "group": EmailCategoryGroup.CUSTOMER_COMMUNICATION.value,
        "label": "Complaint Response",
        "guidance": "Respond empathetically, acknowledge the concern, and state only confirmed actions or next steps.",
    },
    {
        "id": "support_communication",
        "group": EmailCategoryGroup.CUSTOMER_COMMUNICATION.value,
        "label": "Support Communication",
        "guidance": "Provide clear, helpful support guidance with well-structured steps and polite closing.",
    },
    {
        "id": "feedback_request",
        "group": EmailCategoryGroup.CUSTOMER_COMMUNICATION.value,
        "label": "Feedback Request",
        "guidance": "Politely invite concise feedback while respecting the recipient's time.",
    },
)

EMAIL_CATEGORY_MAP = {item["id"]: item for item in EMAIL_GENERATION_CATEGORIES}
EMAIL_CATEGORY_CHOICES = [(item["id"], item["label"]) for item in EMAIL_GENERATION_CATEGORIES]

ALLOWED_PERSONALIZATION_FIELDS = (
    "sender_name",
    "sender_role",
    "sender_organization",
    "recipient_name",
    "recipient_role",
    "recipient_organization",
    "relationship",
)

EMAIL_GEN_MIN_VARIATIONS = 1
EMAIL_GEN_MAX_VARIATIONS = 3
EMAIL_GEN_MAX_KEY_POINTS = 10
EMAIL_GEN_MAX_KEY_POINT_CHARS = 300
EMAIL_GEN_MAX_SHORT_FIELD_CHARS = 160
EMAIL_GEN_MAX_PURPOSE_CHARS = 600
EMAIL_GEN_MAX_CONTEXT_CHARS = 4000
EMAIL_GEN_MAX_INSTRUCTIONS_CHARS = 2000
EMAIL_GEN_IDEMPOTENCY_TTL_SECONDS = 600


# ---------------------------------------------------------------------------
# Phase 11 — Email Writing Improvement Toolkit constants
# ---------------------------------------------------------------------------


class WritingOperation(str, Enum):
    """Supported Phase 11 AI writing improvement operations."""

    REWRITE = "rewrite"
    GRAMMAR = "grammar"
    TONE = "tone"
    SHORTEN = "shorten"
    EXPAND = "expand"
    IMPROVE_PROFESSIONALISM = "improve_professionalism"
    IMPROVE_CLARITY = "improve_clarity"
    IMPROVE_READABILITY = "improve_readability"
    SIMPLIFY_LANGUAGE = "simplify_language"
    IMPROVE_SENTENCE_STRUCTURE = "improve_sentence_structure"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


REWRITE_OBJECTIVES = (
    {
        "id": "professional",
        "label": "Make it more professional",
        "guidance": "Elevate the wording into polished, workplace-appropriate language while preserving every fact and intention.",
    },
    {
        "id": "natural",
        "label": "Make it more natural",
        "guidance": "Smooth out stiff, awkward, or robotic phrasing so the email reads like a genuine, well-written human message.",
    },
    {
        "id": "clearer",
        "label": "Make it clearer",
        "guidance": "Eliminate ambiguity, clarify requests and transitions, and structure ideas so the recipient understands immediately.",
    },
    {
        "id": "concise",
        "label": "Make it more concise",
        "guidance": "Trim wordiness and redundant phrasing without dropping important names, dates, amounts, or requests.",
    },
    {
        "id": "polite",
        "label": "Make it more polite",
        "guidance": "Use courteous, respectful phrasing and appreciative framing while keeping the core message intact.",
    },
    {
        "id": "confident",
        "label": "Make it more confident",
        "guidance": "Replace hesitant qualifiers with clear, assured, constructive wording without sounding aggressive.",
    },
    {
        "id": "formal",
        "label": "Make it more formal",
        "guidance": "Use formal register, complete grammatical phrasing, and respectful conventions suitable for senior or institutional recipients.",
    },
    {
        "id": "friendly",
        "label": "Make it more friendly",
        "guidance": "Adopt a warm, approachable, conversational tone while remaining clear and respectful.",
    },
    {
        "id": "sentence_flow",
        "label": "Improve sentence flow",
        "guidance": "Refine transitions, rhythm, and sentence pacing so paragraphs connect smoothly from opening to close.",
    },
    {
        "id": "readability",
        "label": "Improve overall readability",
        "guidance": "Organize sentences and paragraphs cleanly for effortless scanning without removing any essential detail.",
    },
    {
        "id": "custom",
        "label": "Custom rewrite instructions",
        "guidance": "Follow the user's explicit custom rewrite instructions strictly while preserving all factual details.",
    },
)

REWRITE_OBJECTIVE_MAP = {item["id"]: item for item in REWRITE_OBJECTIVES}
REWRITE_OBJECTIVE_CHOICES = [(item["id"], item["label"]) for item in REWRITE_OBJECTIVES]


GRAMMAR_MODES = (
    {
        "id": "grammar_only",
        "label": "Grammar Only",
        "guidance": "Fix grammatical, spelling, capitalization, and verb-tense errors ONLY. Preserve the user's exact voice, vocabulary, and phrasing wherever grammatically valid.",
    },
    {
        "id": "grammar_punctuation",
        "label": "Grammar + Punctuation",
        "guidance": "Fix grammar, spelling, capitalization, tense inconsistencies, and punctuation (commas, periods, apostrophes, semicolons, quotation marks) without rewriting style unnecessarily.",
    },
    {
        "id": "grammar_clarity",
        "label": "Grammar + Clarity",
        "guidance": "Correct all grammar, spelling, and punctuation mistakes and gently clarify confusing or ambiguous sentences while preserving every fact.",
    },
    {
        "id": "complete_proofreading",
        "label": "Complete Proofreading",
        "guidance": "Perform thorough proofreading covering grammar, spelling, punctuation, capitalization, word usage, tense consistency, and sentence structure while keeping original meaning intact.",
    },
)

GRAMMAR_MODE_MAP = {item["id"]: item for item in GRAMMAR_MODES}
GRAMMAR_MODE_CHOICES = [(item["id"], item["label"]) for item in GRAMMAR_MODES]


TONE_PRESETS = (
    {
        "id": "professional",
        "label": "Professional",
        "guidance": "Polished, courteous, well-structured, and workplace-appropriate without stiffness.",
    },
    {
        "id": "formal",
        "label": "Formal",
        "guidance": "Elevated, dignified register avoiding contractions and slang, suited for official or senior correspondence.",
    },
    {
        "id": "friendly",
        "label": "Friendly",
        "guidance": "Warm, approachable, and personable with natural phrasing that builds rapport.",
    },
    {
        "id": "casual",
        "label": "Casual",
        "guidance": "Relaxed, everyday conversational phrasing appropriate for close peers while staying respectful.",
    },
    {
        "id": "polite",
        "label": "Polite",
        "guidance": "Extra courteous, considerate, and tactful with gracious framing of requests and closings.",
    },
    {
        "id": "confident",
        "label": "Confident",
        "guidance": "Assured, decisive, and poised—removing weak hedging while remaining respectful.",
    },
    {
        "id": "persuasive",
        "label": "Persuasive",
        "guidance": "Compelling and benefit-focused, highlighting clear value and a constructive call to action using only supplied facts.",
    },
    {
        "id": "assertive",
        "label": "Assertive",
        "guidance": "Firm, clear, and direct about expectations or boundaries without becoming rude, hostile, or abrasive.",
    },
    {
        "id": "diplomatic",
        "label": "Diplomatic",
        "guidance": "Tactful, balanced, and de-escalating—framing sensitive points constructively and respectfully.",
    },
    {
        "id": "empathetic",
        "label": "Empathetic",
        "guidance": "Compassionate and understanding—genuinely acknowledging the reader's situation or perspective.",
    },
    {
        "id": "apologetic",
        "label": "Apologetic",
        "guidance": "Sincere, accountable, and solution-oriented—owning the issue cleanly without defensiveness or fabricated excuses.",
    },
    {
        "id": "appreciative",
        "label": "Appreciative",
        "guidance": "Grateful and warm—highlighting genuine thanks and recognition for the recipient's effort or support.",
    },
    {
        "id": "enthusiastic",
        "label": "Enthusiastic",
        "guidance": "Upbeat, energized, and genuinely positive without sounding exaggerated or unprofessional.",
    },
    {
        "id": "direct",
        "label": "Direct",
        "guidance": "Straight-to-the-point, brisk, and crystal clear with minimal filler while remaining civil.",
    },
    {
        "id": "academic",
        "label": "Academic",
        "guidance": "Scholarly, precise, objective, and respectful—suited for faculty, researchers, and academic institutions.",
    },
    {
        "id": "business",
        "label": "Business",
        "guidance": "Results-oriented, crisp commercial communication focused on clarity, alignment, and next steps.",
    },
    {
        "id": "customer_support",
        "label": "Customer Support",
        "guidance": "Helpful, patient, reassuring, and action-oriented—focused on resolving the customer's question clearly.",
    },
    {
        "id": "executive",
        "label": "Executive",
        "guidance": "High-signal, strategic, and concise—leading with the key takeaway and decision points for leadership.",
    },
)

TONE_PRESET_MAP = {item["id"]: item for item in TONE_PRESETS}
TONE_PRESET_CHOICES = [(item["id"], item["label"]) for item in TONE_PRESETS]


TONE_INTENSITIES = (
    {
        "id": "subtle",
        "label": "Subtle",
        "guidance": "Apply a light touch—adjust key phrases gently while staying close to the user's original wording.",
    },
    {
        "id": "balanced",
        "label": "Balanced",
        "guidance": "Apply a clear, natural shift into the target tone across the entire email without overdoing it.",
    },
    {
        "id": "strong",
        "label": "Strong",
        "guidance": "Commit thoroughly to the target tone's voice, cadence, and vocabulary while keeping all original facts identical.",
    },
)

TONE_INTENSITY_MAP = {item["id"]: item for item in TONE_INTENSITIES}
TONE_INTENSITY_CHOICES = [(item["id"], item["label"]) for item in TONE_INTENSITIES]


SHORTEN_MODES = (
    {
        "id": "slightly_shorter",
        "label": "Slightly Shorter",
        "guidance": "Trim roughly 10-15% of words by removing filler and minor redundancy while keeping the full email structure.",
    },
    {
        "id": "shorter_25",
        "label": "25% Shorter",
        "guidance": "Reduce length by roughly 25% by tightening sentences and removing repetition while preserving all key facts and requests.",
    },
    {
        "id": "shorter_50",
        "label": "50% Shorter",
        "guidance": "Reduce length by roughly 50% into a tight, sendable email—retaining essential dates, names, amounts, and core requests. If 50% cannot be reached without dropping critical facts, preserve meaning and note this in warnings.",
    },
    {
        "id": "very_concise",
        "label": "Very Concise",
        "guidance": "Distill the email to the leanest complete, sendable message possible without turning it into a third-person summary.",
    },
    {
        "id": "executive_summary",
        "label": "Executive Summary Style",
        "guidance": "Tighten into an executive-ready email leading with the bottom line and crisp scannable lines while remaining a sendable email (not a third-person meta-summary).",
    },
)

SHORTEN_MODE_MAP = {item["id"]: item for item in SHORTEN_MODES}
SHORTEN_MODE_CHOICES = [(item["id"], item["label"]) for item in SHORTEN_MODES]


EXPAND_MODES = (
    {
        "id": "slightly_expand",
        "label": "Slightly Expand",
        "guidance": "Add gentle polish, smoother transitions, and complete phrasing without adding unnecessary fluff or inventing facts.",
    },
    {
        "id": "more_explanation",
        "label": "Add More Explanation",
        "guidance": "Elaborate clearly on the stated points and rationale using only the facts provided; flag any needed missing details in missing_information.",
    },
    {
        "id": "professional_details",
        "label": "Add Professional Details",
        "guidance": "Enrich the email with professional framing, clear structure, and courteous next-step transitions without fabricating commitments or metrics.",
    },
    {
        "id": "improve_context",
        "label": "Improve Context",
        "guidance": "Clarify the relationship between points and frame the background smoothly so the recipient immediately sees why it matters, without inventing history.",
    },
    {
        "id": "more_descriptive",
        "label": "Make It More Descriptive",
        "guidance": "Use richer, clearer, more expressive phrasing to flesh out the provided ideas while staying 100% faithful to supplied facts.",
    },
    {
        "id": "complete_email",
        "label": "Expand Into a Complete Email",
        "guidance": "Turn brief notes or a short draft into a complete, well-structured email body with greeting, developed paragraphs, and polite closing—never inventing names, dates, or commitments.",
    },
)

EXPAND_MODE_MAP = {item["id"]: item for item in EXPAND_MODES}
EXPAND_MODE_CHOICES = [(item["id"], item["label"]) for item in EXPAND_MODES]


WRITING_IMPROVE_ACTIONS = (
    {
        "id": "improve_professionalism",
        "label": "Improve Professionalism",
        "guidance": "Upgrade the email into polished, courteous, executive-ready professional language while preserving all original facts and intent.",
    },
    {
        "id": "improve_clarity",
        "label": "Improve Clarity",
        "guidance": "Rewrite ambiguous, tangled, or confusing sentences into clear, direct, immediately understandable language.",
    },
    {
        "id": "improve_readability",
        "label": "Improve Readability",
        "guidance": "Improve rhythm, paragraph pacing, and flow so the recipient can read and scan the email effortlessly.",
    },
    {
        "id": "simplify_language",
        "label": "Simplify Language",
        "guidance": "Replace jargon, overly dense words, and convoluted phrasing with plain, natural, accessible wording without losing accuracy.",
    },
    {
        "id": "improve_sentence_structure",
        "label": "Improve Sentence Structure",
        "guidance": "Fix run-ons, fragments, awkward clauses, and repetitive sentence openings while preserving the exact intended meaning.",
    },
)

WRITING_IMPROVE_ACTION_MAP = {item["id"]: item for item in WRITING_IMPROVE_ACTIONS}
WRITING_IMPROVE_ACTION_CHOICES = [(item["id"], item["label"]) for item in WRITING_IMPROVE_ACTIONS]

WRITING_MIN_TEXT_CHARS = 5
WRITING_MAX_TEXT_CHARS = 12000
WRITING_MAX_INSTRUCTIONS_CHARS = 1500
WRITING_IDEMPOTENCY_TTL_SECONDS = 600


# ---------------------------------------------------------------------------
# Phase 12 — Smart Reply, Summarization, Translation & Subject Generator
# ---------------------------------------------------------------------------


class Phase12Operation(str, Enum):
    """Supported Phase 12 AI email intelligence operations."""

    SMART_REPLY = "smart_reply"
    EMAIL_SUMMARIZE = "email_summarize"
    EMAIL_TRANSLATE = "email_translate"
    SUBJECT_GENERATION = "subject_generation"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


SMART_REPLY_OBJECTIVES = (
    {
        "id": "positive_response",
        "label": "Positive Response",
        "guidance": "Respond warmly and affirmatively based strictly on the supplied email and context without inventing extra promises.",
    },
    {
        "id": "negative_response",
        "label": "Negative Response",
        "guidance": "Deliver a clear, respectful, tactful decline or negative answer without inventing excuses or commitments.",
    },
    {
        "id": "neutral_response",
        "label": "Neutral Response",
        "guidance": "Provide a balanced, objective, courteous response acknowledging the message without overcommitting.",
    },
    {
        "id": "accept_invitation",
        "label": "Accept an Invitation",
        "guidance": "Politely accept the invitation referencing only the explicitly stated event details; flag missing logistics if needed.",
    },
    {
        "id": "decline_invitation",
        "label": "Decline an Invitation",
        "guidance": "Politely decline the invitation with gratitude and respect without fabricating reasons or future dates.",
    },
    {
        "id": "request_additional_info",
        "label": "Request Additional Information",
        "guidance": "Courteously ask for the specific details or missing information needed to proceed based on the original email.",
    },
    {
        "id": "confirm_appointment",
        "label": "Confirm an Appointment",
        "guidance": "Clearly confirm the appointment referencing only dates, times, or locations explicitly mentioned in the supplied email.",
    },
    {
        "id": "reschedule_meeting",
        "label": "Reschedule a Meeting",
        "guidance": "Politely ask to reschedule the meeting without inventing replacement dates or times unless explicitly provided by the user.",
    },
    {
        "id": "thank_sender",
        "label": "Thank the Sender",
        "guidance": "Express genuine, concise appreciation referencing only what the sender actually shared or did.",
    },
    {
        "id": "apologize",
        "label": "Apologize",
        "guidance": "Offer a sincere, accountable apology aligned with the supplied context without making up causes or unapproved remedies.",
    },
    {
        "id": "provide_update",
        "label": "Provide an Update",
        "guidance": "Share a clear, factual status update using strictly the information supplied in the email and user instructions.",
    },
    {
        "id": "request_clarification",
        "label": "Request Clarification",
        "guidance": "Politely ask focused clarifying questions on ambiguous points present in the original email.",
    },
    {
        "id": "follow_up",
        "label": "Follow Up",
        "guidance": "Write a courteous, concise follow-up checking on status or next steps without inventing urgency or deadlines.",
    },
    {
        "id": "custom",
        "label": "Custom Response",
        "guidance": "Follow the user's explicit custom reply instructions strictly while remaining faithful to the supplied email facts.",
    },
)

SMART_REPLY_OBJECTIVE_MAP = {item["id"]: item for item in SMART_REPLY_OBJECTIVES}
SMART_REPLY_OBJECTIVE_CHOICES = [(item["id"], item["label"]) for item in SMART_REPLY_OBJECTIVES]


SUMMARY_FORMATS = (
    {
        "id": "short",
        "label": "Short Summary",
        "guidance": "Deliver a compact high-level paragraph summarizing the core purpose and main takeaway of the email.",
    },
    {
        "id": "detailed",
        "label": "Detailed Summary",
        "guidance": "Provide a thorough, well-structured summary capturing all substantive points, context, and decisions without adding outside assumptions.",
    },
    {
        "id": "bullet_points",
        "label": "Bullet-Point Summary",
        "guidance": "Present the email's essential points in crisp, scannable prose and structured key points.",
    },
    {
        "id": "executive",
        "label": "Executive Summary",
        "guidance": "Lead immediately with the bottom line, key decisions, risks, and required next steps in crisp executive language.",
    },
    {
        "id": "key_information",
        "label": "Key Information Summary",
        "guidance": "Focus on concrete facts explicitly stated in the email: people, organizations, dates, amounts, and references.",
    },
    {
        "id": "action_items",
        "label": "Action Items Summary",
        "guidance": "Prioritize explicit tasks, requests, owners, due dates, and unresolved questions stated in the email without inventing owners or deadlines.",
    },
)

SUMMARY_FORMAT_MAP = {item["id"]: item for item in SUMMARY_FORMATS}
SUMMARY_FORMAT_CHOICES = [(item["id"], item["label"]) for item in SUMMARY_FORMATS]


SUMMARY_LENGTHS = (
    {
        "id": "very_short",
        "label": "Very Short",
        "guidance": "Keep the main summary to 1–2 concise sentences covering only the core takeaway.",
    },
    {
        "id": "short",
        "label": "Short",
        "guidance": "Keep the main summary to 2–4 crisp sentences covering the purpose and key outcome.",
    },
    {
        "id": "medium",
        "label": "Medium",
        "guidance": "Write a balanced 1–2 paragraph summary covering context, main points, and next steps.",
    },
    {
        "id": "detailed",
        "label": "Detailed",
        "guidance": "Write a comprehensive multi-paragraph summary preserving all important nuances and details present in the email.",
    },
)

SUMMARY_LENGTH_MAP = {item["id"]: item for item in SUMMARY_LENGTHS}
SUMMARY_LENGTH_CHOICES = [(item["id"], item["label"]) for item in SUMMARY_LENGTHS]


TRANSLATION_LANGUAGES = (
    {"code": "en", "name": "English", "native_name": "English", "rtl": False},
    {"code": "te", "name": "Telugu", "native_name": "తెలుగు", "rtl": False},
    {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "rtl": False},
    {"code": "ta", "name": "Tamil", "native_name": "தமிழ்", "rtl": False},
    {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "rtl": False},
    {"code": "ml", "name": "Malayalam", "native_name": "മലയാളം", "rtl": False},
    {"code": "bn", "name": "Bengali", "native_name": "বাংলা", "rtl": False},
    {"code": "mr", "name": "Marathi", "native_name": "मराठी", "rtl": False},
    {"code": "gu", "name": "Gujarati", "native_name": "ગુજરાતી", "rtl": False},
    {"code": "pa", "name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "rtl": False},
    {"code": "ur", "name": "Urdu", "native_name": "اردو", "rtl": True},
    {"code": "es", "name": "Spanish", "native_name": "Español", "rtl": False},
    {"code": "fr", "name": "French", "native_name": "Français", "rtl": False},
    {"code": "de", "name": "German", "native_name": "Deutsch", "rtl": False},
    {"code": "pt", "name": "Portuguese", "native_name": "Português", "rtl": False},
    {"code": "ja", "name": "Japanese", "native_name": "日本語", "rtl": False},
    {"code": "ko", "name": "Korean", "native_name": "한국어", "rtl": False},
    {"code": "zh", "name": "Chinese", "native_name": "中文", "rtl": False},
    {"code": "ar", "name": "Arabic", "native_name": "العربية", "rtl": True},
    {"code": "ru", "name": "Russian", "native_name": "Русский", "rtl": False},
)

TRANSLATION_LANGUAGE_BY_CODE = {item["code"]: item for item in TRANSLATION_LANGUAGES}
TRANSLATION_LANGUAGE_BY_NAME = {item["name"].lower(): item for item in TRANSLATION_LANGUAGES}
TRANSLATION_SOURCE_AUTO = "auto"


TRANSLATION_MODES = (
    {
        "id": "natural",
        "label": "Natural Translation",
        "guidance": "Translate idiomatically so the message reads smoothly and naturally to a native speaker while preserving exact meaning.",
    },
    {
        "id": "formal",
        "label": "Formal Translation",
        "guidance": "Use respectful, formal register and honorific conventions appropriate for senior or official correspondence in the target language.",
    },
    {
        "id": "professional",
        "label": "Professional Translation",
        "guidance": "Use polished, workplace-appropriate phrasing suitable for business and client email correspondence.",
    },
    {
        "id": "simple",
        "label": "Simple Language Translation",
        "guidance": "Use clear, plain, easily understood phrasing in the target language without dropping important facts.",
    },
    {
        "id": "literal",
        "label": "Literal Translation",
        "guidance": "Stay closely aligned to the original wording and sentence structure while remaining grammatically intelligible.",
    },
)

TRANSLATION_MODE_MAP = {item["id"]: item for item in TRANSLATION_MODES}
TRANSLATION_MODE_CHOICES = [(item["id"], item["label"]) for item in TRANSLATION_MODES]


SUBJECT_CATEGORIES = (
    {
        "id": "professional",
        "label": "Professional",
        "guidance": "Clear, polished workplace subject lines stating the email's concrete topic.",
    },
    {
        "id": "business",
        "label": "Business",
        "guidance": "Direct, outcome-oriented commercial subject lines referencing the actual business topic.",
    },
    {
        "id": "academic",
        "label": "Academic",
        "guidance": "Respectful, structured subject lines suitable for professors, departments, or academic correspondence.",
    },
    {
        "id": "job_application",
        "label": "Job Application",
        "guidance": "Clear candidacy subject lines referencing only the role, name, or details explicitly present in the email.",
    },
    {
        "id": "internship",
        "label": "Internship",
        "guidance": "Concise, respectful internship inquiry or application subject lines grounded strictly in the email body.",
    },
    {
        "id": "meeting_request",
        "label": "Meeting Request",
        "guidance": "Actionable meeting subject lines highlighting the stated topic without inventing dates or times.",
    },
    {
        "id": "follow_up",
        "label": "Follow-up",
        "guidance": "Courteous follow-up subject lines referencing the actual prior topic without fabricated urgency.",
    },
    {
        "id": "customer_communication",
        "label": "Customer Communication",
        "guidance": "Helpful, transparent customer-facing subject lines referencing only stated order, ticket, or service details.",
    },
    {
        "id": "personal",
        "label": "Personal",
        "guidance": "Warm, natural, clear personal subject lines matching the actual message.",
    },
    {
        "id": "general",
        "label": "General",
        "guidance": "Clear, accurate, concise subject lines directly reflecting the email's real content.",
    },
)

SUBJECT_CATEGORY_MAP = {item["id"]: item for item in SUBJECT_CATEGORIES}
SUBJECT_CATEGORY_CHOICES = [(item["id"], item["label"]) for item in SUBJECT_CATEGORIES]


PHASE12_MIN_EMAIL_CHARS = 5
PHASE12_MAX_EMAIL_CHARS = 15000
PHASE12_MAX_CONTEXT_CHARS = 4000
PHASE12_MAX_INSTRUCTIONS_CHARS = 1500
PHASE12_MAX_PURPOSE_CHARS = 500
PHASE12_MAX_SHORT_FIELD_CHARS = 160
SMART_REPLY_MIN_VARIATIONS = 1
SMART_REPLY_MAX_VARIATIONS = 3
SUBJECT_MIN_SUGGESTIONS = 3
SUBJECT_MAX_SUGGESTIONS = 5
SUBJECT_MAX_CHARS = 160
PHASE12_IDEMPOTENCY_TTL_SECONDS = 600



