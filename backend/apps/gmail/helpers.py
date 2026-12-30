"""Pure-Python Gmail synchronization, label, search, and retry helpers.

Zero Django imports so all validation, Gmail query building, local search parsing,
label normalization, and backoff rules can be unit-tested with Python's stdlib.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

GMAIL_API_BASE_URL = "https://gmail.googleapis.com/gmail/v1/users/me"

# System labels documented by Google Gmail API v1
SYSTEM_LABELS_META = {
    "INBOX": {"name": "Inbox", "folder": "primary", "sort_order": 10},
    "STARRED": {"name": "Starred", "folder": "primary", "sort_order": 20},
    "IMPORTANT": {"name": "Important", "folder": "primary", "sort_order": 30},
    "SENT": {"name": "Sent", "folder": "primary", "sort_order": 40},
    "DRAFT": {"name": "Drafts", "folder": "primary", "sort_order": 50},
    "SPAM": {"name": "Spam", "folder": "secondary", "sort_order": 60},
    "TRASH": {"name": "Trash", "folder": "secondary", "sort_order": 70},
    "UNREAD": {"name": "Unread", "folder": "flag", "sort_order": 80},
    "CATEGORY_PERSONAL": {"name": "Primary", "folder": "category", "sort_order": 110},
    "CATEGORY_SOCIAL": {"name": "Social", "folder": "category", "sort_order": 120},
    "CATEGORY_PROMOTIONS": {"name": "Promotions", "folder": "category", "sort_order": 130},
    "CATEGORY_UPDATES": {"name": "Updates", "folder": "category", "sort_order": 140},
    "CATEGORY_FORUMS": {"name": "Forums", "folder": "category", "sort_order": 150},
}

VALID_SYNC_SCOPE_PRESETS = frozenset({"inbox_only", "inbox_and_starred", "selected_labels"})
VALID_SORT_OPTIONS = frozenset({"newest", "oldest", "sender", "subject"})

MIN_WINDOW_DAYS = 1
MAX_WINDOW_DAYS = 365
DEFAULT_WINDOW_DAYS = 30

MIN_MAX_MESSAGES = 10
MAX_MESSAGES_HARD_LIMIT = 500
DEFAULT_MAX_MESSAGES = 100

MIN_PAGE_SIZE = 1
MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 20

_LABEL_ID_RE = re.compile(r"^[A-Za-z0-9_/-]{1,128}$")
_SEARCH_TOKEN_RE = re.compile(r'(?P<key>[a-zA-Z]+):(?:"(?P<quoted>[^"]+)"|(?P<value>\S+))')


def normalize_system_label_name(gmail_label_id: str, raw_name: str = "") -> str:
    """Return human-readable label name for Gmail system labels or user labels."""
    lid = str(gmail_label_id or "").strip()
    if lid in SYSTEM_LABELS_META:
        return SYSTEM_LABELS_META[lid]["name"]
    cleaned = str(raw_name or lid).strip()
    return cleaned[:160] if cleaned else lid


def validate_selective_sync_config(
    raw_config: dict | None = None,
    *,
    default_window_days: int = DEFAULT_WINDOW_DAYS,
    default_max_messages: int = DEFAULT_MAX_MESSAGES,
    max_messages_limit: int = MAX_MESSAGES_HARD_LIMIT,
) -> dict:
    """Validate and normalize selective initial synchronization parameters safely."""
    cfg = raw_config if isinstance(raw_config, dict) else {}

    preset = str(cfg.get("scope_preset") or "inbox_only").strip().lower()
    if preset not in VALID_SYNC_SCOPE_PRESETS:
        raise ValueError(
            "Invalid scope_preset. Must be one of: inbox_only, inbox_and_starred, selected_labels."
        )

    raw_labels = cfg.get("selected_label_ids") or []
    if isinstance(raw_labels, str):
        raw_labels = [item.strip() for item in raw_labels.split(",") if item.strip()]
    if not isinstance(raw_labels, list | tuple):
        raise ValueError("selected_label_ids must be a list of Gmail label IDs.")

    cleaned_labels: list[str] = []
    for item in raw_labels:
        lid = str(item or "").strip()
        if not lid:
            continue
        if not _LABEL_ID_RE.match(lid):
            raise ValueError(f"Invalid Gmail label ID format: {lid[:32]}")
        if lid not in cleaned_labels:
            cleaned_labels.append(lid)

    if preset == "selected_labels" and not cleaned_labels:
        cleaned_labels = ["INBOX"]

    try:
        recent_days = int(cfg.get("recent_days", default_window_days))
    except (TypeError, ValueError) as exc:
        raise ValueError("recent_days must be an integer.") from exc
    if recent_days < MIN_WINDOW_DAYS or recent_days > MAX_WINDOW_DAYS:
        raise ValueError(
            f"recent_days must be between {MIN_WINDOW_DAYS} and {MAX_WINDOW_DAYS} days."
        )

    hard_cap = max(MIN_MAX_MESSAGES, min(int(max_messages_limit), MAX_MESSAGES_HARD_LIMIT))
    try:
        max_messages = int(cfg.get("max_messages", default_max_messages))
    except (TypeError, ValueError) as exc:
        raise ValueError("max_messages must be an integer.") from exc
    if max_messages < MIN_MAX_MESSAGES or max_messages > hard_cap:
        raise ValueError(f"max_messages must be between {MIN_MAX_MESSAGES} and {hard_cap}.")

    include_drafts = bool(cfg.get("include_drafts", True))
    include_spam_trash = bool(cfg.get("include_spam_trash", False))

    return {
        "scope_preset": preset,
        "selected_label_ids": cleaned_labels[:20],
        "recent_days": recent_days,
        "max_messages": max_messages,
        "include_drafts": include_drafts,
        "include_spam_trash": include_spam_trash,
    }


def build_gmail_list_params_for_sync(sync_config: dict) -> dict:
    """Translate validated selective sync config into safe Gmail API users.messages.list params."""
    preset = sync_config.get("scope_preset", "inbox_only")
    recent_days = int(sync_config.get("recent_days", DEFAULT_WINDOW_DAYS))
    include_spam_trash = bool(sync_config.get("include_spam_trash", False))

    query_parts = [f"newer_than:{recent_days}d"]
    label_ids: list[str] = []

    if preset == "inbox_only":
        label_ids = ["INBOX"]
    elif preset == "inbox_and_starred":
        query_parts.append("(in:inbox OR is:starred)")
    elif preset == "selected_labels":
        selected = sync_config.get("selected_label_ids") or ["INBOX"]
        if len(selected) == 1:
            label_ids = [selected[0]]
        else:
            # Gmail API labelIds uses logical AND; use OR query for multi-label selective sync
            or_terms = []
            for lid in selected:
                safe_term = lid.lower().replace("category_", "")
                if lid == "INBOX":
                    or_terms.append("in:inbox")
                elif lid == "STARRED":
                    or_terms.append("is:starred")
                elif lid == "IMPORTANT":
                    or_terms.append("is:important")
                elif lid == "SENT":
                    or_terms.append("in:sent")
                elif lid == "DRAFT":
                    or_terms.append("in:drafts")
                elif lid == "SPAM":
                    or_terms.append("in:spam")
                    include_spam_trash = True
                elif lid == "TRASH":
                    or_terms.append("in:trash")
                    include_spam_trash = True
                elif lid.startswith("CATEGORY_"):
                    or_terms.append(f"category:{safe_term}")
                else:
                    or_terms.append(f"label:{lid}")
            query_parts.append("(" + " OR ".join(or_terms) + ")")

    params: dict = {
        "q": " ".join(query_parts),
        "includeSpamTrash": "true" if include_spam_trash else "false",
    }
    if label_ids:
        params["labelIds"] = label_ids
    return params


def parse_local_gmail_search_query(raw_query: str | None) -> dict:
    """Parse a user search query supporting common Gmail-style operators locally.

    Locally supported operators (applied safely via parameterized ORM filters):
    - `from:<text>`
    - `to:<text>`
    - `subject:<text>`
    - `label:<label_id_or_name>`
    - `is:unread` / `is:read` / `is:starred` / `is:important`
    - `has:attachment`
    Remaining free-text terms match subject, sender, recipient, snippet, and body_text.
    """
    text = str(raw_query or "").strip()[:300]
    parsed = {
        "terms": [],
        "from_filter": "",
        "to_filter": "",
        "subject_filter": "",
        "label_filter": "",
        "is_unread": None,
        "is_starred": None,
        "is_important": None,
        "has_attachment": None,
    }
    if not text:
        return parsed

    consumed_spans: list[tuple[int, int]] = []
    for match in _SEARCH_TOKEN_RE.finditer(text):
        key = match.group("key").lower()
        val = (match.group("quoted") or match.group("value") or "").strip()
        if not val:
            continue

        handled = True
        if key == "from":
            parsed["from_filter"] = val[:160]
        elif key == "to":
            parsed["to_filter"] = val[:160]
        elif key == "subject":
            parsed["subject_filter"] = val[:160]
        elif key in {"label", "in"}:
            parsed["label_filter"] = val[:128]
        elif key == "is":
            low = val.lower()
            if low == "unread":
                parsed["is_unread"] = True
            elif low == "read":
                parsed["is_unread"] = False
            elif low == "starred":
                parsed["is_starred"] = True
            elif low == "important":
                parsed["is_important"] = True
            else:
                handled = False
        elif key == "has" and val.lower() in {"attachment", "attachments"}:
            parsed["has_attachment"] = True
        else:
            handled = False

        if handled:
            consumed_spans.append(match.span())

    # Collect remaining free-text tokens outside matched operator spans
    remaining_chars = []
    last_idx = 0
    for start, end in consumed_spans:
        remaining_chars.append(text[last_idx:start])
        last_idx = end
    remaining_chars.append(text[last_idx:])
    leftover = " ".join("".join(remaining_chars).split())
    if leftover:
        parsed["terms"] = [tok for tok in leftover.split(" ") if tok][:8]

    return parsed


def classify_gmail_api_error(status_code: int, payload: dict | None = None) -> dict:
    """Classify a Gmail HTTP error into safe internal category without exposing raw payloads."""
    body = payload if isinstance(payload, dict) else {}
    error_obj = body.get("error") if isinstance(body.get("error"), dict) else {}
    reasons: list[str] = []
    for item in error_obj.get("errors") or []:
        if isinstance(item, dict) and item.get("reason"):
            reasons.append(str(item["reason"]).strip())
    error_status = str(error_obj.get("status") or "").strip().upper()

    if status_code == 401:
        return {"category": "unauthorized", "retryable": False, "code": "gmail_unauthorized"}

    if status_code == 403:
        if any(r in {"rateLimitExceeded", "userRateLimitExceeded", "quotaExceeded"} for r in reasons):
            return {"category": "rate_limit", "retryable": True, "code": "gmail_rate_limited"}
        if any(
            r in {"insufficientPermissions", "accessNotConfigured", "forbidden"}
            for r in reasons
        ) or error_status == "PERMISSION_DENIED":
            return {
                "category": "permission_denied",
                "retryable": False,
                "code": "gmail_permission_denied",
            }
        return {"category": "forbidden", "retryable": False, "code": "gmail_forbidden"}

    if status_code == 404:
        return {"category": "not_found", "retryable": False, "code": "gmail_resource_not_found"}

    if status_code == 429:
        return {"category": "rate_limit", "retryable": True, "code": "gmail_rate_limited"}

    if status_code >= 500:
        return {
            "category": "server_error",
            "retryable": True,
            "code": f"gmail_upstream_{status_code}",
        }

    return {"category": "client_error", "retryable": False, "code": f"gmail_http_{status_code}"}


def compute_backoff_seconds(attempt: int, *, base_seconds: float = 0.75, retry_after: float | None = None) -> float:
    """Compute bounded exponential backoff delay in seconds (capped at 10s)."""
    if retry_after is not None:
        try:
            ra = float(retry_after)
            if ra > 0:
                return min(ra, 10.0)
        except (TypeError, ValueError):
            pass
    delay = base_seconds * (2 ** max(0, int(attempt)))
    return min(delay, 10.0)


def parse_internal_date_ms(internal_date_raw) -> tuple[int, datetime | None]:
    """Convert Gmail internalDate (epoch milliseconds string/int) into (ms, UTC datetime)."""
    if internal_date_raw is None or internal_date_raw == "":
        return 0, None
    try:
        ms = int(str(internal_date_raw).strip())
        if ms <= 0:
            return 0, None
        dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
        return ms, dt
    except (TypeError, ValueError, OSError, OverflowError):
        return 0, None


def clamp_pagination(
    page_raw,
    page_size_raw,
    *,
    max_size: int = MAX_PAGE_SIZE,
    default_size: int = DEFAULT_PAGE_SIZE,
) -> tuple[int, int]:
    """Clamp pagination inputs safely to bounded limits."""
    effective_max = max(MIN_PAGE_SIZE, min(int(max_size or MAX_PAGE_SIZE), MAX_PAGE_SIZE))
    effective_default = max(MIN_PAGE_SIZE, min(int(default_size or DEFAULT_PAGE_SIZE), effective_max))
    try:
        page = max(1, int(page_raw or 1))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(page_size_raw or effective_default)
    except (TypeError, ValueError):
        page_size = effective_default
    page_size = max(MIN_PAGE_SIZE, min(page_size, effective_max))
    return page, page_size


def normalize_sort_option(sort_raw: str | None) -> str:
    cleaned = str(sort_raw or "newest").strip().lower()
    return cleaned if cleaned in VALID_SORT_OPTIONS else "newest"
