"""Pure-Python Phase 13 helpers for Email Templates, Draft Versions & Advanced Search.

Zero Django imports so all template variable parsing, validation, safe rendering,
version comparison diffing, snapshot policy, and search query tokenization are
directly executable and unit-testable in any Python 3.11+ environment.
"""

from __future__ import annotations

import difflib
import html
import re
from typing import Any

from apps.emails.sanitizer import sanitize_email_html

# ---------------------------------------------------------------------------
# Template Category Taxonomy (Configurable, 5 Groups + Custom = 29 Categories)
# ---------------------------------------------------------------------------

TEMPLATE_CATEGORY_GROUPS: tuple[dict[str, Any], ...] = (
    {
        "id": "professional",
        "label": "Professional",
        "description": "Business inquiries, meetings, updates, proposals, and partner outreach.",
        "categories": (
            {
                "id": "business_inquiry",
                "label": "Business Inquiry",
                "description": "Initial outreach regarding products, services, or commercial questions.",
            },
            {
                "id": "meeting_request",
                "label": "Meeting Request",
                "description": "Propose an agenda, time window, and attendees for a meeting.",
            },
            {
                "id": "project_update",
                "label": "Project Update",
                "description": "Structured milestone, blocker, and next-step status updates.",
            },
            {
                "id": "client_communication",
                "label": "Client Communication",
                "description": "Day-to-day deliverables, check-ins, and account updates for clients.",
            },
            {
                "id": "business_proposal",
                "label": "Business Proposal",
                "description": "Formal scope, value summary, and call to action for a proposal.",
            },
            {
                "id": "partnership_request",
                "label": "Partnership Request",
                "description": "Strategic collaboration, co-marketing, or alliance introductions.",
            },
        ),
    },
    {
        "id": "academic",
        "label": "Academic",
        "description": "University, faculty, coursework, leave, and academic administration emails.",
        "categories": (
            {
                "id": "professor_communication",
                "label": "Professor Communication",
                "description": "Office hours, coursework questions, and faculty correspondence.",
            },
            {
                "id": "assignment_clarification",
                "label": "Assignment Clarification",
                "description": "Ask for specific rubric, scope, or submission clarification.",
            },
            {
                "id": "leave_request",
                "label": "Leave Request",
                "description": "Formal absence notification or excused leave request.",
            },
            {
                "id": "internship_request",
                "label": "Internship Request",
                "description": "Academic credit or faculty-endorsed internship inquiries.",
            },
            {
                "id": "recommendation_request",
                "label": "Recommendation Request",
                "description": "Request a letter of recommendation with context and deadlines.",
            },
            {
                "id": "college_administration",
                "label": "College Administration",
                "description": "Registrar, financial aid, transcript, and enrollment requests.",
            },
        ),
    },
    {
        "id": "career",
        "label": "Career",
        "description": "Job applications, recruiters, interviews, referrals, and resume outreach.",
        "categories": (
            {
                "id": "job_application",
                "label": "Job Application",
                "description": "Cover note and application email for an open role.",
            },
            {
                "id": "internship_application",
                "label": "Internship Application",
                "description": "Targeted internship application with background and availability.",
            },
            {
                "id": "recruiter_outreach",
                "label": "Recruiter Outreach",
                "description": "Proactive introduction to a recruiter or hiring manager.",
            },
            {
                "id": "interview_follow_up",
                "label": "Interview Follow-up",
                "description": "Post-interview thank-you note reinforcing key discussion points.",
            },
            {
                "id": "referral_request",
                "label": "Referral Request",
                "description": "Polite request for an employee referral with role details.",
            },
            {
                "id": "resume_submission",
                "label": "Resume Submission",
                "description": "Direct resume submission for consideration or talent pool.",
            },
        ),
    },
    {
        "id": "personal",
        "label": "Personal",
        "description": "Invitations, appreciation notes, apologies, and everyday requests.",
        "categories": (
            {
                "id": "invitation",
                "label": "Invitation",
                "description": "Event, gathering, or celebration invitations.",
            },
            {
                "id": "thank_you",
                "label": "Thank You",
                "description": "Warm appreciation for help, hospitality, or time.",
            },
            {
                "id": "apology",
                "label": "Apology",
                "description": "Sincere apology with ownership and next steps.",
            },
            {
                "id": "personal_update",
                "label": "Personal Update",
                "description": "Life updates and staying in touch with personal contacts.",
            },
            {
                "id": "general_request",
                "label": "General Request",
                "description": "Everyday favors, questions, or scheduling coordination.",
            },
        ),
    },
    {
        "id": "customer",
        "label": "Customer",
        "description": "Customer support, service requests, complaints, and feedback loops.",
        "categories": (
            {
                "id": "customer_inquiry",
                "label": "Customer Inquiry",
                "description": "Responses to prospective or current customer questions.",
            },
            {
                "id": "service_request",
                "label": "Service Request",
                "description": "Initiate, confirm, or follow up on a service ticket.",
            },
            {
                "id": "complaint_response",
                "label": "Complaint Response",
                "description": "Empathetic acknowledgment and resolution plan for an issue.",
            },
            {
                "id": "support_communication",
                "label": "Support Communication",
                "description": "Troubleshooting guidance, status updates, and ticket closure.",
            },
            {
                "id": "feedback_request",
                "label": "Feedback Request",
                "description": "Invite customer reviews, testimonials, or product feedback.",
            },
        ),
    },
    {
        "id": "custom",
        "label": "Custom",
        "description": "User-defined custom templates that do not fit standard groups.",
        "categories": (
            {
                "id": "custom",
                "label": "Custom",
                "description": "Flexible category for custom workflows and personal templates.",
            },
        ),
    },
)

TEMPLATE_CATEGORY_LOOKUP: dict[str, dict[str, str]] = {}
for _group in TEMPLATE_CATEGORY_GROUPS:
    for _cat in _group["categories"]:
        TEMPLATE_CATEGORY_LOOKUP[_cat["id"]] = {
            "id": _cat["id"],
            "label": _cat["label"],
            "description": _cat["description"],
            "group": _group["id"],
            "group_label": _group["label"],
        }

TEMPLATE_CATEGORY_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (cat_id, info["label"]) for cat_id, info in TEMPLATE_CATEGORY_LOOKUP.items()
)

TEMPLATE_GROUP_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (g["id"], g["label"]) for g in TEMPLATE_CATEGORY_GROUPS
)

# Standard variable metadata hints (custom variables are also fully supported)
STANDARD_TEMPLATE_VARIABLES: dict[str, dict[str, Any]] = {
    "recipient_name": {"display_label": "Recipient Name", "required": True},
    "sender_name": {"display_label": "Sender Name", "required": True},
    "company_name": {"display_label": "Company Name", "required": False},
    "role_title": {"display_label": "Role Title", "required": False},
    "date": {"display_label": "Date", "required": False},
    "deadline": {"display_label": "Deadline", "required": False},
    "project_name": {"display_label": "Project Name", "required": False},
    "meeting_time": {"display_label": "Meeting Time", "required": False},
    "topic": {"display_label": "Topic", "required": False},
    "organization_name": {"display_label": "Organization Name", "required": False},
    "course_name": {"display_label": "Course Name", "required": False},
}

# Safety & sizing constants
MAX_TEMPLATE_NAME_LENGTH = 140
MAX_TEMPLATE_DESCRIPTION_LENGTH = 500
MAX_TEMPLATE_TAGS = 15
MAX_TEMPLATE_TAG_LENGTH = 40
MAX_TEMPLATE_VARIABLES = 40
MAX_VARIABLE_NAME_LENGTH = 64
MAX_VARIABLE_VALUE_LENGTH = 500
MAX_VERSION_DESCRIPTION_LENGTH = 240
MAX_VERSIONS_PER_DRAFT = 50
SIGNIFICANT_EDIT_CHAR_DELTA = 120
SIGNIFICANT_EDIT_COOLDOWN_SECONDS = 300
MAX_SEARCH_QUERY_LENGTH = 200
MAX_SEARCH_TERMS = 10

# Strictly allow simple identifier placeholders like {{recipient_name}}
# Rejects expressions, dots, brackets, quotes, semicolons, or code injection.
_PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z][a-zA-Z0-9_]{0,63})\s*\}\}")
_VALID_VAR_NAME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")
_SENSITIVE_DEFAULT_VAR_TOKENS = (
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "private_key",
    "ssn",
    "credit_card",
)


def get_category_info(category_id: str) -> dict[str, str] | None:
    """Return normalized category metadata if valid, else None."""
    if not isinstance(category_id, str):
        return None
    return TEMPLATE_CATEGORY_LOOKUP.get(category_id.strip().lower())


def get_category_group(category_id: str) -> str:
    """Resolve the category group ID for a validated category ID."""
    info = get_category_info(category_id)
    return info["group"] if info else "custom"


def variable_name_to_label(variable_name: str) -> str:
    """Convert snake_case variable name into a clean human-readable display label."""
    if variable_name in STANDARD_TEMPLATE_VARIABLES:
        return STANDARD_TEMPLATE_VARIABLES[variable_name]["display_label"]
    parts = [p for p in variable_name.replace("-", "_").split("_") if p]
    return " ".join(part.capitalize() for part in parts) or variable_name


def is_valid_variable_name(variable_name: str) -> bool:
    """Validate that a template variable name is a safe identifier."""
    if not isinstance(variable_name, str):
        return False
    return bool(_VALID_VAR_NAME_PATTERN.match(variable_name.strip()))


def extract_template_variables(subject: str = "", body_html: str = "") -> list[str]:
    """Detect all {{variable_name}} placeholders in subject and body_html in stable order."""
    detected: list[str] = []
    seen: set[str] = set()
    for text in (subject or "", body_html or ""):
        if not isinstance(text, str):
            continue
        for match in _PLACEHOLDER_PATTERN.finditer(text):
            var_name = match.group(1)
            if var_name not in seen:
                seen.add(var_name)
                detected.append(var_name)
            if len(detected) >= MAX_TEMPLATE_VARIABLES:
                return detected
    return detected


def normalize_tags(raw_tags: Any) -> list[str]:
    """Clean, validate, and deduplicate template tags."""
    if raw_tags is None:
        return []
    if isinstance(raw_tags, str):
        items = [part.strip() for part in raw_tags.split(",")]
    elif isinstance(raw_tags, (list, tuple, set)):
        items = [str(item).strip() for item in raw_tags]
    else:
        raise ValueError("Tags must be provided as a list of strings.")

    normalized: list[str] = []
    seen: set[str] = set()
    for tag in items:
        if not tag:
            continue
        cleaned = re.sub(r"\s+", " ", tag)[:MAX_TEMPLATE_TAG_LENGTH]
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            normalized.append(cleaned)
        if len(normalized) >= MAX_TEMPLATE_TAGS:
            break
    return normalized


def normalize_template_variables_meta(
    subject: str = "",
    body_html: str = "",
    explicit_variables: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Merge auto-detected {{variables}} with explicit variable metadata safely.

    - Auto-detected placeholders always appear so the user can fill them.
    - Explicit definitions can mark variables required/optional, supply labels,
      or provide safe non-secret defaults.
    - Rejects malformed variable names and strips secret-like default values.
    """
    detected_order = extract_template_variables(subject, body_html)
    explicit_by_name: dict[str, dict[str, Any]] = {}
    ordered_names: list[str] = list(detected_order)

    if explicit_variables:
        if not isinstance(explicit_variables, list):
            raise ValueError("Template variables must be a list.")
        for idx, item in enumerate(explicit_variables):
            if not isinstance(item, dict):
                raise ValueError(f"Variable definition at index {idx} must be an object.")
            raw_name = str(item.get("variable_name", "")).strip()
            if not is_valid_variable_name(raw_name):
                raise ValueError(
                    f"Invalid template variable name '{raw_name}'. "
                    "Use letters, numbers, and underscores starting with a letter."
                )
            display_label = str(item.get("display_label", "")).strip() or variable_name_to_label(raw_name)
            display_label = display_label[:80]
            required = bool(item.get("required", False))
            default_value = str(item.get("default_value", "") or "").strip()[:MAX_VARIABLE_VALUE_LENGTH]
            # Never persist sensitive default values for secret-like variable names
            lower_name = raw_name.lower()
            if any(token in lower_name for token in _SENSITIVE_DEFAULT_VAR_TOKENS):
                default_value = ""
            explicit_by_name[raw_name] = {
                "variable_name": raw_name,
                "display_label": display_label,
                "required": required,
                "default_value": default_value,
            }
            if raw_name not in ordered_names and len(ordered_names) < MAX_TEMPLATE_VARIABLES:
                ordered_names.append(raw_name)

    merged: list[dict[str, Any]] = []
    for order_idx, name in enumerate(ordered_names[:MAX_TEMPLATE_VARIABLES]):
        if name in explicit_by_name:
            meta = dict(explicit_by_name[name])
        else:
            std = STANDARD_TEMPLATE_VARIABLES.get(name)
            meta = {
                "variable_name": name,
                "display_label": std["display_label"] if std else variable_name_to_label(name),
                "required": bool(std["required"]) if std else False,
                "default_value": "",
            }
        meta["sort_order"] = order_idx
        merged.append(meta)
    return merged


def _replace_placeholders_plain(text: str, resolved_map: dict[str, str]) -> str:
    """Single-pass non-recursive replacement for plain text (e.g. subject lines)."""

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in resolved_map:
            return resolved_map[name]
        return match.group(0)

    return _PLACEHOLDER_PATTERN.sub(_sub, text or "")


def _replace_placeholders_html(raw_html: str, resolved_map: dict[str, str]) -> str:
    """Single-pass non-recursive HTML-escaped replacement for rich-text bodies.

    Every variable value is strictly HTML-escaped before insertion so user-supplied
    values can never inject tags, scripts, or event handlers. Newlines inside values
    are converted to <br> safely after escaping.
    """

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in resolved_map:
            escaped = html.escape(resolved_map[name], quote=True)
            return escaped.replace("\r\n", "\n").replace("\n", "<br>")
        return match.group(0)

    return _PLACEHOLDER_PATTERN.sub(_sub, raw_html or "")


def render_template_with_variables(
    subject: str,
    body_html: str,
    variables_meta: list[dict[str, Any]] | None = None,
    supplied_values: dict[str, Any] | None = None,
    *,
    strict_required: bool = False,
) -> dict[str, Any]:
    """Safely render a template's subject and HTML body with supplied variable values.

    Security guarantees:
    - Zero eval(), exec(), or string format() execution.
    - Single-pass regex substitution (prevents recursive placeholder expansion).
    - Every variable value is HTML-escaped before insertion into HTML and then
      passed through sanitize_email_html().
    - Never fabricates missing values or auto-injects private user data.
    """
    meta_list = normalize_template_variables_meta(subject, body_html, variables_meta)
    supplied = supplied_values if isinstance(supplied_values, dict) else {}

    resolved_map: dict[str, str] = {}
    missing_required: list[str] = []
    unresolved_optional: list[str] = []
    used_variables: list[str] = []

    for meta in meta_list:
        name = meta["variable_name"]
        raw_val = supplied.get(name)
        if raw_val is None or str(raw_val).strip() == "":
            default_val = str(meta.get("default_value") or "").strip()
            if default_val:
                value = default_val
            else:
                if meta.get("required"):
                    missing_required.append(name)
                else:
                    unresolved_optional.append(name)
                continue
        else:
            value = str(raw_val).strip()

        if len(value) > MAX_VARIABLE_VALUE_LENGTH:
            value = value[:MAX_VARIABLE_VALUE_LENGTH]
        resolved_map[name] = value
        used_variables.append(name)

    if strict_required and missing_required:
        return {
            "is_valid": False,
            "missing_required": missing_required,
            "unresolved_optional": unresolved_optional,
            "used_variables": used_variables,
            "rendered_subject": subject or "",
            "rendered_body_html": body_html or "",
            "rendered_body_text": "",
            "word_count": 0,
            "character_count": 0,
        }

    # Plain-text subject rendering: strip CR/LF to prevent email header injection
    rendered_subject = _replace_placeholders_plain(subject or "", resolved_map)
    rendered_subject = re.sub(r"[\r\n]+", " ", rendered_subject).strip()[:255]

    # HTML body rendering: escape every variable value, then run full HTML sanitizer
    raw_rendered_html = _replace_placeholders_html(body_html or "", resolved_map)
    clean_html, plain_text, word_count, char_count = sanitize_email_html(raw_rendered_html)

    return {
        "is_valid": len(missing_required) == 0,
        "missing_required": missing_required,
        "unresolved_optional": unresolved_optional,
        "used_variables": used_variables,
        "rendered_subject": rendered_subject,
        "rendered_body_html": clean_html,
        "rendered_body_text": plain_text,
        "word_count": word_count,
        "character_count": char_count,
    }


# ---------------------------------------------------------------------------
# Draft Version Snapshot Policy & Deterministic Visual Diff Engine
# ---------------------------------------------------------------------------


def should_auto_snapshot(
    prev_subject: str,
    prev_body_text: str,
    next_subject: str,
    next_body_text: str,
    seconds_since_last_version: float | None,
) -> bool:
    """Decide whether a regular edit warrants an automatic background version snapshot.

    Prevents spamming versions on every TipTap autosave keystroke while still
    preserving meaningful manual revisions after a cooldown or large rewrite.
    """
    prev_subj = (prev_subject or "").strip()
    next_subj = (next_subject or "").strip()
    prev_text = (prev_body_text or "").strip()
    next_text = (next_body_text or "").strip()

    if prev_subj == next_subj and prev_text == next_text:
        return False

    # Do not snapshot when transitioning from a completely blank unsaved draft
    if not prev_subj and not prev_text:
        return False

    # Compute real character delta using SequenceMatcher (handles in-place edits)
    sm = difflib.SequenceMatcher(None, prev_text, next_text)
    ratio = sm.ratio()
    approx_changed_chars = max(
        abs(len(next_text) - len(prev_text)),
        int((1.0 - ratio) * max(len(prev_text), len(next_text))),
    )
    subject_changed = prev_subj != next_subj

    # Major edit threshold: significant rewrite or substantial body change
    if approx_changed_chars >= SIGNIFICANT_EDIT_CHAR_DELTA:
        if seconds_since_last_version is None or seconds_since_last_version >= 60:
            return True

    # Cooldown-based snapshot for moderate edits or subject changes
    if seconds_since_last_version is None or seconds_since_last_version >= SIGNIFICANT_EDIT_COOLDOWN_SECONDS:
        if subject_changed or approx_changed_chars >= 25:
            return True

    return False


def _count_words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def _compute_inline_word_segments(old_line: str, new_line: str) -> list[dict[str, str]]:
    """Compute fine-grained word-level diff segments for a modified line."""
    old_tokens = re.findall(r"\S+|\s+", old_line)
    new_tokens = re.findall(r"\S+|\s+", new_line)
    matcher = difflib.SequenceMatcher(None, old_tokens, new_tokens)
    segments: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            segments.append({"type": "equal", "text": "".join(old_tokens[i1:i2])})
        elif tag == "delete":
            segments.append({"type": "removed", "text": "".join(old_tokens[i1:i2])})
        elif tag == "insert":
            segments.append({"type": "added", "text": "".join(new_tokens[j1:j2])})
        elif tag == "replace":
            if i2 > i1:
                segments.append({"type": "removed", "text": "".join(old_tokens[i1:i2])})
            if j2 > j1:
                segments.append({"type": "added", "text": "".join(new_tokens[j1:j2])})
    return segments


def compute_version_diff(
    previous_subject: str,
    previous_body_text: str,
    current_subject: str,
    current_body_text: str,
) -> dict[str, Any]:
    """Compute a real, structured comparison between two draft snapshots.

    All outputs are plain-text structured tokens (never raw unescaped HTML) so the
    frontend can render them safely with React text nodes in side-by-side or stacked views.
    """
    prev_subj = (previous_subject or "").strip()
    curr_subj = (current_subject or "").strip()
    prev_text = (previous_body_text or "").replace("\r\n", "\n")
    curr_text = (current_body_text or "").replace("\r\n", "\n")

    subject_changed = prev_subj != curr_subj
    subject_segments = (
        _compute_inline_word_segments(prev_subj, curr_subj)
        if subject_changed
        else ([{"type": "equal", "text": curr_subj}] if curr_subj else [])
    )

    prev_lines = prev_text.split("\n") if prev_text else []
    curr_lines = curr_text.split("\n") if curr_text else []

    matcher = difflib.SequenceMatcher(None, prev_lines, curr_lines)
    diff_rows: list[dict[str, Any]] = []
    added_lines = 0
    removed_lines = 0
    modified_lines = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                line = prev_lines[i1 + offset]
                diff_rows.append(
                    {
                        "type": "equal",
                        "previous_line_number": i1 + offset + 1,
                        "current_line_number": j1 + offset + 1,
                        "previous_text": line,
                        "current_text": line,
                        "inline_segments": [{"type": "equal", "text": line}],
                    }
                )
        elif tag == "delete":
            for idx in range(i1, i2):
                removed_lines += 1
                diff_rows.append(
                    {
                        "type": "removed",
                        "previous_line_number": idx + 1,
                        "current_line_number": None,
                        "previous_text": prev_lines[idx],
                        "current_text": "",
                        "inline_segments": [{"type": "removed", "text": prev_lines[idx]}],
                    }
                )
        elif tag == "insert":
            for idx in range(j1, j2):
                added_lines += 1
                diff_rows.append(
                    {
                        "type": "added",
                        "previous_line_number": None,
                        "current_line_number": idx + 1,
                        "previous_text": "",
                        "current_text": curr_lines[idx],
                        "inline_segments": [{"type": "added", "text": curr_lines[idx]}],
                    }
                )
        elif tag == "replace":
            old_chunk = prev_lines[i1:i2]
            new_chunk = curr_lines[j1:j2]
            paired = min(len(old_chunk), len(new_chunk))
            for offset in range(paired):
                modified_lines += 1
                diff_rows.append(
                    {
                        "type": "modified",
                        "previous_line_number": i1 + offset + 1,
                        "current_line_number": j1 + offset + 1,
                        "previous_text": old_chunk[offset],
                        "current_text": new_chunk[offset],
                        "inline_segments": _compute_inline_word_segments(
                            old_chunk[offset], new_chunk[offset]
                        ),
                    }
                )
            for offset in range(paired, len(old_chunk)):
                removed_lines += 1
                diff_rows.append(
                    {
                        "type": "removed",
                        "previous_line_number": i1 + offset + 1,
                        "current_line_number": None,
                        "previous_text": old_chunk[offset],
                        "current_text": "",
                        "inline_segments": [{"type": "removed", "text": old_chunk[offset]}],
                    }
                )
            for offset in range(paired, len(new_chunk)):
                added_lines += 1
                diff_rows.append(
                    {
                        "type": "added",
                        "previous_line_number": None,
                        "current_line_number": j1 + offset + 1,
                        "previous_text": "",
                        "current_text": new_chunk[offset],
                        "inline_segments": [{"type": "added", "text": new_chunk[offset]}],
                    }
                )

    prev_words = _count_words(prev_text)
    curr_words = _count_words(curr_text)
    prev_chars = len(prev_text)
    curr_chars = len(curr_text)

    has_changes = subject_changed or added_lines > 0 or removed_lines > 0 or modified_lines > 0

    return {
        "has_changes": has_changes,
        "subject_changed": subject_changed,
        "previous_subject": prev_subj,
        "current_subject": curr_subj,
        "subject_segments": subject_segments,
        "diff_rows": diff_rows,
        "summary": {
            "added_lines": added_lines,
            "removed_lines": removed_lines,
            "modified_lines": modified_lines,
            "previous_word_count": prev_words,
            "current_word_count": curr_words,
            "word_delta": curr_words - prev_words,
            "previous_character_count": prev_chars,
            "current_character_count": curr_chars,
            "character_delta": curr_chars - prev_chars,
        },
    }


# ---------------------------------------------------------------------------
# Advanced Search Query Tokenizer & Relevance Scorer
# ---------------------------------------------------------------------------


def tokenize_search_query(raw_query: str | None) -> list[str]:
    """Parse a user search query into safe, bounded, lowercase search terms.

    Supports quoted phrases and multi-word partial matching while rejecting
    excessive query lengths or excessive term counts.
    """
    if not raw_query or not isinstance(raw_query, str):
        return []
    cleaned = raw_query.strip()[:MAX_SEARCH_QUERY_LENGTH]
    if not cleaned:
        return []

    tokens: list[str] = []
    # Match quoted phrases or non-whitespace terms
    for match in re.finditer(r'"([^"]+)"|(\S+)', cleaned):
        phrase = (match.group(1) or match.group(2) or "").strip().lower()
        if phrase and phrase not in tokens:
            tokens.append(phrase)
        if len(tokens) >= MAX_SEARCH_TERMS:
            break
    return tokens


def compute_relevance_score(
    terms: list[str],
    *,
    primary_text: str = "",
    secondary_text: str = "",
    metadata_text: str = "",
) -> int:
    """Deterministic relevance score for sorting matched drafts/templates."""
    if not terms:
        return 0
    primary = (primary_text or "").lower()
    secondary = (secondary_text or "").lower()
    meta = (metadata_text or "").lower()
    score = 0
    for term in terms:
        if term in primary:
            score += 30
            if primary.startswith(term):
                score += 15
        if term in meta:
            score += 15
        if term in secondary:
            score += 10
    return score
