"""Pure-Python constants, catalogs, and mandatory disclaimers for Phase 17."""

from enum import Enum

ATS_ESTIMATE_DISCLAIMER = (
    "Application-generated estimate only. This score reflects transparent structure, clarity, "
    "and keyword-coverage heuristics and does NOT represent any employer's real ATS calculation "
    "or guarantee interviews or hiring outcomes."
)

DOCUMENT_COMPARISON_DISCLAIMER = (
    "Automated textual comparison only. This output is provided for informational review and "
    "does NOT constitute legal advice, formal contract review, or a determination of legal equivalence."
)

VOICE_PRIVACY_DISCLOSURE = (
    "Browser speech recognition may transmit microphone audio to your browser vendor's cloud "
    "speech service depending on browser and OS implementation. On-device-only processing is not "
    "guaranteed. Server-side transcription, when explicitly enabled and invoked, sends uploaded "
    "audio to the configured server AI provider and does not store raw audio by default."
)

OCR_LIMITATION_MESSAGE = (
    "This PDF appears to be scanned or image-only with little or no selectable text. "
    "OCR is not currently installed in this environment, so no text was fabricated. "
    "Upload a text-selectable PDF, DOCX, or TXT file, or wait for OCR support."
)


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    OCR_REQUIRED = "ocr_required"
    PASSWORD_PROTECTED = "password_protected"
    EXTRACTION_INSUFFICIENT = "extraction_insufficient"
    FAILED = "failed"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


class ResumeAnalysisType(str, Enum):
    QUALITY_ATS = "quality_ats"
    JOB_MATCH = "job_match"
    IMPROVEMENT = "improvement"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


class DocumentType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    CSV = "csv"
    XLSX = "xlsx"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.upper()) for item in cls]


class DocumentOperationType(str, Enum):
    SUMMARIZE = "summarize"
    ASK = "ask"
    EXTRACT = "extract"
    COMPARE = "compare"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


RESUME_ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt"})
RESUME_ALLOWED_MIME_TYPES = {
    ".pdf": frozenset({"application/pdf"}),
    ".docx": frozenset(
        {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/zip",
            "application/octet-stream",
        }
    ),
    ".txt": frozenset({"text/plain", "application/octet-stream"}),
}

DOCUMENT_ALLOWED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt", ".csv", ".xlsx"})
DOCUMENT_ALLOWED_MIME_TYPES = {
    **RESUME_ALLOWED_MIME_TYPES,
    ".csv": frozenset({"text/csv", "text/plain", "application/csv", "application/vnd.ms-excel"}),
    ".xlsx": frozenset(
        {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/zip",
            "application/octet-stream",
        }
    ),
}

CANONICAL_MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

AUDIO_ALLOWED_EXTENSIONS = frozenset({".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".flac"})
CANONICAL_AUDIO_MIME_BY_EXT = {
    ".webm": "audio/webm",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".flac": "audio/flac",
}

BLOCKED_DANGEROUS_EXTENSIONS = frozenset(
    {
        ".exe",
        ".dll",
        ".bat",
        ".cmd",
        ".com",
        ".msi",
        ".scr",
        ".pif",
        ".vbs",
        ".js",
        ".jse",
        ".mjs",
        ".cjs",
        ".ps1",
        ".sh",
        ".bash",
        ".zsh",
        ".jar",
        ".war",
        ".py",
        ".php",
        ".rb",
        ".pl",
        ".html",
        ".htm",
        ".xhtml",
        ".svg",
        ".docm",
        ".xlsm",
        ".pptm",
        ".dotm",
        ".xltm",
        ".hta",
        ".lnk",
        ".iso",
        ".img",
        ".dmg",
        ".pkg",
        ".app",
        ".elf",
        ".so",
        ".dylib",
    }
)

DOCUMENT_SUMMARY_STYLES = (
    {
        "id": "short",
        "label": "Short Summary",
        "guidance": "Produce a concise 2-4 sentence overview capturing only the main purpose and outcome.",
    },
    {
        "id": "detailed",
        "label": "Detailed Summary",
        "guidance": "Provide a thorough multi-paragraph summary preserving substantive facts, numbers, and nuances.",
    },
    {
        "id": "bullet",
        "label": "Bullet-Point Summary",
        "guidance": "Present crisp, scannable prose backed by clear bulleted key points.",
    },
    {
        "id": "executive",
        "label": "Executive Summary",
        "guidance": "Lead with the core takeaway, key decisions, risks, dates, and required next steps.",
    },
    {
        "id": "key_points",
        "label": "Key Points & Facts",
        "guidance": "Highlight concrete facts explicitly stated in the document: people, dates, figures, and terms.",
    },
    {
        "id": "section_wise",
        "label": "Section-Wise Summary",
        "guidance": "Break down the summary section by section with page/heading references where present.",
    },
)
DOCUMENT_SUMMARY_STYLE_MAP = {item["id"]: item for item in DOCUMENT_SUMMARY_STYLES}

RESUME_IMPROVE_FOCUS_AREAS = frozenset(
    {
        "overall",
        "summary",
        "experience_bullets",
        "projects",
        "skills",
        "formatting_grammar",
    }
)

VOICE_SPEECH_LANGUAGES = (
    {"code": "en-US", "short_code": "en", "name": "English (US)", "native_name": "English (US)", "rtl": False},
    {"code": "en-IN", "short_code": "en", "name": "English (India)", "native_name": "English (India)", "rtl": False},
    {"code": "te-IN", "short_code": "te", "name": "Telugu", "native_name": "తెలుగు", "rtl": False},
    {"code": "hi-IN", "short_code": "hi", "name": "Hindi", "native_name": "हिन्दी", "rtl": False},
    {"code": "ta-IN", "short_code": "ta", "name": "Tamil", "native_name": "தமிழ்", "rtl": False},
    {"code": "kn-IN", "short_code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "rtl": False},
    {"code": "ml-IN", "short_code": "ml", "name": "Malayalam", "native_name": "മലയാളം", "rtl": False},
    {"code": "bn-IN", "short_code": "bn", "name": "Bengali", "native_name": "বাংলা", "rtl": False},
    {"code": "mr-IN", "short_code": "mr", "name": "Marathi", "native_name": "मराठी", "rtl": False},
    {"code": "gu-IN", "short_code": "gu", "name": "Gujarati", "native_name": "ગુજરાતી", "rtl": False},
    {"code": "pa-IN", "short_code": "pa", "name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "rtl": False},
    {"code": "ur-IN", "short_code": "ur", "name": "Urdu", "native_name": "اردو", "rtl": True},
)
VOICE_LANGUAGE_BY_CODE = {item["code"]: item for item in VOICE_SPEECH_LANGUAGES}

VOICE_EMAIL_PURPOSES = (
    {
        "id": "professional",
        "label": "Professional Email",
        "guidance": "Write a polished, clear, workplace-appropriate email conveying the speaker's exact intent.",
    },
    {
        "id": "meeting_request",
        "label": "Meeting Request",
        "guidance": "Clearly propose a meeting using only dates, times, or topics stated by the speaker.",
    },
    {
        "id": "leave_request",
        "label": "Leave Request",
        "guidance": "Politely request leave with only the stated dates, reason, and coverage details.",
    },
    {
        "id": "job_application",
        "label": "Job Application",
        "guidance": "Introduce candidacy concisely using strictly the background mentioned in the transcript.",
    },
    {
        "id": "follow_up",
        "label": "Follow-Up",
        "guidance": "Draft a courteous follow-up checking on prior context without fabricating deadlines.",
    },
    {
        "id": "thank_you",
        "label": "Thank-You",
        "guidance": "Express sincere, specific gratitude grounded strictly in the speaker's words.",
    },
    {
        "id": "apology",
        "label": "Apology",
        "guidance": "Offer a clear, accountable apology without inventing excuses or unstated remedies.",
    },
    {
        "id": "business_inquiry",
        "label": "Business Inquiry",
        "guidance": "Frame a concise, credible business inquiry with concrete next-step questions.",
    },
    {
        "id": "info_request",
        "label": "Information Request",
        "guidance": "Politely ask for the exact information or clarification requested in the transcript.",
    },
    {
        "id": "general",
        "label": "General Email",
        "guidance": "Organize the dictated message naturally into a clean, sendable email.",
    },
)
VOICE_PURPOSE_MAP = {item["id"]: item for item in VOICE_EMAIL_PURPOSES}

VOICE_EMAIL_TONES = frozenset(
    {
        "professional",
        "formal",
        "friendly",
        "polite",
        "casual",
        "confident",
        "direct",
        "empathetic",
        "apologetic",
        "appreciative",
    }
)
VOICE_EMAIL_FORMALITIES = frozenset({"very_formal", "formal", "balanced", "relaxed"})
VOICE_EMAIL_LENGTHS = frozenset({"short", "medium", "detailed"})

# Safe OOXML archive expansion limits (anti-zip-bomb / anti-XXE)
OOXML_MAX_ENTRIES = 250
OOXML_MAX_UNCOMPRESSED_BYTES = 40 * 1024 * 1024  # 40 MB
OOXML_MAX_XML_PART_BYTES = 12 * 1024 * 1024  # 12 MB
