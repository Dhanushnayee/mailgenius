"""Pure-Python RFC 5322 / MIME email builder & attachment security utilities for Phase 16.

Zero Django imports so MIME construction, UTF-8 / multilingual Unicode encoding (including
Telugu, Hindi, accented scripts, and emoji), HTML XSS sanitization, header injection
prevention, cross-field recipient deduplication, magic-byte file signature inspection,
and 25 MB MIME/base64 size enforcement can be unit-tested deterministically with stdlib.
"""

from __future__ import annotations

import base64
import math
import os
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.headerregistry import Address
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import format_datetime

from apps.emails.sanitizer import sanitize_email_html

# Gmail API v1 documented maximum MIME message size (~35 MB upload limit; 25 MB safe message cap)
GMAIL_DEFAULT_MAX_RAW_MESSAGE_BYTES = 25 * 1024 * 1024
GMAIL_DEFAULT_MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
GMAIL_DEFAULT_MAX_ATTACHMENTS = 10
GMAIL_DEFAULT_MAX_RECIPIENTS_PER_FIELD = 50
GMAIL_DEFAULT_MAX_TOTAL_RECIPIENTS = 100
MAX_SUBJECT_LENGTH = 255
MAX_ATTACHMENT_FILENAME_LENGTH = 180

# Allowlisted outgoing attachment extensions & canonical server-determined MIME types
EXTENSION_TO_CANONICAL_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".zip": "application/zip",
}

ALLOWED_OUTGOING_EXTENSIONS = frozenset(EXTENSION_TO_CANONICAL_MIME.keys())
ALLOWED_OUTGOING_MIME_TYPES = frozenset(EXTENSION_TO_CANONICAL_MIME.values())

# Strictly blocked executable, script, macro-enabled, and active-content extensions
BLOCKED_OUTGOING_EXTENSIONS = frozenset(
    {
        ".exe",
        ".bat",
        ".cmd",
        ".com",
        ".msi",
        ".scr",
        ".pif",
        ".js",
        ".jse",
        ".mjs",
        ".cjs",
        ".vbs",
        ".vbe",
        ".wsf",
        ".wsh",
        ".ps1",
        ".psm1",
        ".psd1",
        ".sh",
        ".bash",
        ".zsh",
        ".csh",
        ".ksh",
        ".jar",
        ".war",
        ".ear",
        ".class",
        ".dll",
        ".so",
        ".dylib",
        ".sys",
        ".drv",
        ".cpl",
        ".hta",
        ".html",
        ".htm",
        ".xhtml",
        ".mhtml",
        ".svg",
        ".svgz",
        ".php",
        ".phtml",
        ".py",
        ".pyc",
        ".pyw",
        ".rb",
        ".pl",
        ".cgi",
        ".asp",
        ".aspx",
        ".jsp",
        ".reg",
        ".lnk",
        ".iso",
        ".img",
        ".dmg",
        ".pkg",
        ".deb",
        ".rpm",
        ".apk",
        ".app",
        ".ipa",
        ".gadget",
        ".inf",
        ".scf",
        ".url",
        ".ade",
        ".adp",
        ".chm",
        ".ins",
        ".isp",
        ".mdb",
        ".msc",
        ".msp",
        ".mst",
        ".sct",
        ".vb",
        ".docm",
        ".xlsm",
        ".pptm",
        ".dotm",
        ".xltm",
        ".potm",
    }
)

_EXECUTABLE_MAGIC_PREFIXES = (
    b"MZ",  # Windows PE/DOS executable
    b"\x7fELF",  # Linux ELF binary
    b"\xfe\xed\xfa\xce",  # Mach-O 32-bit BE
    b"\xfe\xed\xfa\xcf",  # Mach-O 64-bit BE
    b"\xce\xfa\xed\xfe",  # Mach-O 32-bit LE
    b"\xcf\xfa\xed\xfe",  # Mach-O 64-bit LE
    b"\xca\xfe\xba\xbe",  # Mach-O universal / Java class
    b"#!",  # Unix script shebang
)

_ACTIVE_MARKUP_MARKERS = (
    b"<script",
    b"<!doctype html",
    b"<html",
    b"<svg",
    b"<?php",
    b"<iframe",
    b"<object",
    b"<embed",
)

_ZIP_MAGIC_PREFIXES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

_CTRL_OR_CRLF_RE = re.compile(r"[\r\n\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_ADDRESS_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)
_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{8,128}$")
_SAFE_GMAIL_MESSAGE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,128}$")
_SAFE_DOMAIN_RE = re.compile(r"^[a-z0-9.-]{1,128}$")
_BASE64URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")


@dataclass(frozen=True)
class OutgoingAttachmentPayload:
    """In-memory verified attachment payload passed to `GmailMessageBuilder`."""

    attachment_id: str
    filename: str
    content_type: str
    content_bytes: bytes
    source: str = "gmail_outgoing"


@dataclass(frozen=True)
class BuiltMimeMessage:
    """Result returned by `GmailMessageBuilder.build()`."""

    raw_bytes: bytes
    raw_base64url: str
    mime_size_bytes: int
    base64url_size_bytes: int
    rfc_message_id: str
    sender_email: str
    to_recipients: list[str]
    cc_recipients: list[str]
    bcc_recipients: list[str]
    duplicate_notices: list[dict]
    subject: str
    body_text: str
    body_html: str
    body_preview_snippet: str
    has_html_body: bool
    has_attachments: bool
    attachment_metadata: list[dict] = field(default_factory=list)
    content_type_top: str = ""


def contains_header_injection(value: str) -> bool:
    """Return True if a header string contains CR, LF, NUL, or unsafe control bytes."""
    if not isinstance(value, str):
        return True
    return bool(_CTRL_OR_CRLF_RE.search(value))


def normalize_and_validate_email(raw_email: str) -> str:
    """Validate and normalize a single recipient/sender email address strictly."""
    if not isinstance(raw_email, str):
        raise ValueError("Email address must be a string.")
    if contains_header_injection(raw_email):
        raise ValueError("Email address contains invalid control or newline characters.")
    cleaned = raw_email.strip()
    if not cleaned or len(cleaned) > 254:
        raise ValueError("Enter a valid email address.")
    if any(ch in cleaned for ch in ("<", ">", ",", ";", '"', "(", ")", "\\", " ", "\t")):
        raise ValueError(f"Invalid email address syntax: '{cleaned[:64]}'.")
    if not _EMAIL_ADDRESS_RE.match(cleaned):
        raise ValueError(f"Invalid email address format: '{cleaned[:64]}'.")
    local, domain = cleaned.rsplit("@", 1)
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError(f"Invalid email address format: '{cleaned[:64]}'.")
    if ".." in domain:
        raise ValueError(f"Invalid email domain: '{cleaned[:64]}'.")
    return f"{local.lower()}@{domain.lower()}"


def validate_and_normalize_recipients(
    to_list: list[str] | tuple[str, ...] | None,
    cc_list: list[str] | tuple[str, ...] | None = None,
    bcc_list: list[str] | tuple[str, ...] | None = None,
    *,
    max_per_field: int = GMAIL_DEFAULT_MAX_RECIPIENTS_PER_FIELD,
    max_total: int = GMAIL_DEFAULT_MAX_TOTAL_RECIPIENTS,
    require_at_least_one: bool = True,
) -> dict:
    """Validate, normalize, and deduplicate To/CC/BCC recipient lists.

    Cross-field duplicate policy (explicit & deterministic):
    - Within a single field, duplicates are silently collapsed after lowercase normalization.
    - Across fields, highest recipient visibility wins (`To` > `CC` > `BCC`). Any address
      duplicated in a lower-visibility field is removed from that lower field and reported
      in `duplicate_notices` so the confirmation preview explains the adjustment transparently.
    """
    field_inputs = [
        ("to", "To", to_list),
        ("cc", "CC", cc_list),
        ("bcc", "BCC", bcc_list),
    ]
    per_field_deduped: dict[str, list[str]] = {"to": [], "cc": [], "bcc": []}
    field_errors: dict[str, list[str]] = {}

    for key, label, raw_values in field_inputs:
        if raw_values is None:
            continue
        if not isinstance(raw_values, (list, tuple)):
            field_errors[f"{key}_recipients"] = [f"{label} must be a list of email addresses."]
            continue
        if len(raw_values) > max_per_field:
            field_errors[f"{key}_recipients"] = [
                f"You can include at most {max_per_field} recipients in {label}."
            ]
            continue

        seen_local: set[str] = set()
        invalid: list[str] = []
        for item in raw_values:
            if not isinstance(item, str):
                invalid.append(str(item)[:64])
                continue
            trimmed = item.strip()
            if not trimmed:
                continue
            try:
                normalized = normalize_and_validate_email(trimmed)
            except ValueError:
                invalid.append(trimmed[:64])
                continue
            if normalized not in seen_local:
                seen_local.add(normalized)
                per_field_deduped[key].append(normalized)

        if invalid:
            sample = ", ".join(invalid[:3])
            suffix = f" (+{len(invalid) - 3} more)" if len(invalid) > 3 else ""
            field_errors[f"{key}_recipients"] = [
                f"Invalid email address(es) in {label}: {sample}{suffix}."
            ]

    if field_errors:
        first_msg = next(iter(field_errors.values()))[0]
        err = ValueError(first_msg)
        err.field_errors = field_errors  # type: ignore[attr-defined]
        raise err

    # Cross-field duplicate resolution: To > CC > BCC
    seen_global: dict[str, str] = {}
    resolved: dict[str, list[str]] = {"to": [], "cc": [], "bcc": []}
    duplicate_notices: list[dict] = []

    for key, label in (("to", "To"), ("cc", "CC"), ("bcc", "BCC")):
        for addr in per_field_deduped[key]:
            if addr in seen_global:
                kept_in = seen_global[addr]
                duplicate_notices.append(
                    {
                        "email": addr,
                        "kept_in": kept_in,
                        "removed_from": key,
                        "message": (
                            f"{addr} was listed in both {kept_in.upper()} and {label}. "
                            f"Kept in {kept_in.upper()} to avoid duplicate delivery."
                        ),
                    }
                )
                continue
            seen_global[addr] = key
            resolved[key].append(addr)

    total_count = len(resolved["to"]) + len(resolved["cc"]) + len(resolved["bcc"])
    if require_at_least_one and total_count == 0:
        err = ValueError("Add at least one recipient in To, CC, or BCC before sending.")
        err.field_errors = {  # type: ignore[attr-defined]
            "to_recipients": ["Add at least one valid recipient before sending."]
        }
        raise err

    if total_count > max_total:
        err = ValueError(
            f"A single email can include at most {max_total} unique recipients across To, CC, and BCC."
        )
        err.field_errors = {  # type: ignore[attr-defined]
            "to_recipients": [
                f"Maximum {max_total} total recipients allowed across To, CC, and BCC."
            ]
        }
        raise err

    return {
        "to_recipients": resolved["to"],
        "cc_recipients": resolved["cc"],
        "bcc_recipients": resolved["bcc"],
        "recipient_count": total_count,
        "duplicate_notices": duplicate_notices,
    }


def validate_idempotency_key(raw_key: str | None) -> str:
    """Validate an application-level send idempotency key (8-128 safe ASCII characters)."""
    if not raw_key or not isinstance(raw_key, str):
        raise ValueError("An idempotency_key is required to prevent duplicate email sends.")
    cleaned = raw_key.strip()
    if not _IDEMPOTENCY_KEY_RE.match(cleaned):
        raise ValueError(
            "idempotency_key must be 8 to 128 characters using letters, numbers, '.', '_', ':', or '-'."
        )
    return cleaned


def build_safe_gmail_message_url(provider_message_id: str | None) -> str | None:
    """Construct a safe Gmail web URL strictly for validated provider message identifiers."""
    if not provider_message_id or not isinstance(provider_message_id, str):
        return None
    cleaned = provider_message_id.strip()
    if not _SAFE_GMAIL_MESSAGE_ID_RE.match(cleaned):
        return None
    return f"https://mail.google.com/mail/u/0/#sent/{cleaned}"


def generate_rfc_message_id(
    attempt_id: str | uuid.UUID | None = None,
    *,
    sender_email: str | None = None,
) -> str:
    """Generate a unique RFC 5322 Message-ID header for safe read-only reconciliation."""
    token = str(attempt_id or uuid.uuid4()).strip().lower()
    token = re.sub(r"[^a-z0-9-]", "", token) or uuid.uuid4().hex
    domain = "mailgenius.local"
    if sender_email and "@" in sender_email:
        candidate = sender_email.rsplit("@", 1)[1].strip().lower()
        if _SAFE_DOMAIN_RE.match(candidate) and "." in candidate and ".." not in candidate:
            domain = candidate
    return f"<mg-{token}@{domain}>"


def sanitize_attachment_filename(raw_name: str | None) -> tuple[str, str]:
    """Sanitize a user-supplied attachment filename and validate its extension safely.

    Returns `(safe_filename, normalized_extension)`.
    Blocks path traversal (`..`, `/`, `\\`), NUL/control characters, double executable
    extensions (e.g. `invoice.exe.pdf`), and unsupported/blocked file types.
    """
    if not raw_name or not isinstance(raw_name, str):
        raise ValueError("Attachment filename is required.")

    if "\x00" in raw_name or "\r" in raw_name or "\n" in raw_name:
        raise ValueError("Attachment filename contains invalid control characters.")

    normalized = unicodedata.normalize("NFC", raw_name).strip()
    # Explicitly reject traversal attempts before stripping separators
    segments = re.split(r"[/\\]+", normalized)
    if any(seg == ".." for seg in segments):
        raise ValueError("Invalid attachment filename (path traversal is not allowed).")

    basename = segments[-1].strip().strip(".")
    # Remove remaining control chars and header-breaking delimiters
    basename = re.sub(r'[\x00-\x1f\x7f"<>|:*?;]+', "_", basename).strip()
    if not basename or basename in {".", ".."}:
        raise ValueError("Invalid attachment filename.")

    _, ext = os.path.splitext(basename)
    ext_lower = ext.lower()
    if not ext_lower:
        raise ValueError("Attachment must include a valid file extension.")
    if ext_lower in BLOCKED_OUTGOING_EXTENSIONS:
        raise ValueError(f"File type '{ext_lower}' is blocked for security reasons.")
    if ext_lower not in ALLOWED_OUTGOING_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext_lower}'. Allowed types: PDF, Word, Excel, PowerPoint, "
            "TXT, CSV, PNG, JPG, GIF, WEBP, ZIP."
        )

    # Reject disguised double extensions such as "invoice.exe.pdf" or "resume.js.docx"
    parts = basename.split(".")
    if len(parts) > 2:
        for middle_ext in parts[1:-1]:
            candidate = f".{middle_ext.strip().lower()}"
            if candidate in BLOCKED_OUTGOING_EXTENSIONS:
                raise ValueError(
                    f"Suspicious double file extension containing '{candidate}' is not allowed."
                )

    stem = basename[: -len(ext)].strip() or "attachment"
    max_stem_len = max(1, MAX_ATTACHMENT_FILENAME_LENGTH - len(ext_lower))
    if len(stem) > max_stem_len:
        stem = stem[:max_stem_len].rstrip(" ._") or "attachment"

    safe_filename = f"{stem}{ext_lower}"
    return safe_filename, ext_lower


def inspect_outgoing_file_signature(
    raw_bytes: bytes,
    ext_lower: str,
    declared_mime: str = "",
) -> str:
    """Inspect real file bytes against magic signatures and return canonical MIME type.

    Never trusts browser-supplied `Content-Type` headers alone. Rejects empty files,
    executables, scripts, active HTML/SVG disguised under safe extensions, and corrupted
    or mismatched magic headers.
    """
    if not isinstance(raw_bytes, (bytes, bytearray)) or len(raw_bytes) == 0:
        raise ValueError("Empty files (0 bytes) cannot be attached.")

    ext = (ext_lower or "").strip().lower()
    if ext not in ALLOWED_OUTGOING_EXTENSIONS:
        raise ValueError(f"Unsupported file extension '{ext}'.")

    head = bytes(raw_bytes[:512])
    head_stripped = head.lstrip(b" \t\r\n")
    head_lower = head_stripped.lower()

    # 1. Universal executable/binary signature rejection (applies even to .txt/.csv/.pdf)
    for magic in _EXECUTABLE_MAGIC_PREFIXES:
        if head.startswith(magic):
            raise ValueError(
                "Executable or script binary content is blocked, even when renamed."
            )

    # 2. Active HTML/SVG/PHP smuggling check for non-ZIP binary & text attachments
    if ext in {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".csv"}:
        for marker in _ACTIVE_MARKUP_MARKERS:
            if marker in head_lower:
                raise ValueError(
                    "Active HTML, script, or SVG content cannot be attached under this file type."
                )

    # 3. Positive magic-byte checks matching the validated extension
    if ext == ".pdf":
        if not head[:16].lstrip(b" \t\r\n").startswith(b"%PDF-"):
            raise ValueError("File does not have a valid PDF signature (%PDF-).")
    elif ext == ".png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("File does not have a valid PNG image signature.")
    elif ext in {".jpg", ".jpeg"}:
        if not head.startswith(b"\xff\xd8\xff"):
            raise ValueError("File does not have a valid JPEG image signature.")
    elif ext == ".gif":
        if not (head.startswith(b"GIF87a") or head.startswith(b"GIF89a")):
            raise ValueError("File does not have a valid GIF image signature.")
    elif ext == ".webp":
        if not (len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
            raise ValueError("File does not have a valid WEBP image signature.")
    elif ext in {".zip", ".docx", ".xlsx", ".pptx"}:
        if not head.startswith(_ZIP_MAGIC_PREFIXES):
            raise ValueError(
                f"File does not have a valid archive/Office signature for '{ext}'."
            )
    elif ext in {".doc", ".xls", ".ppt"}:
        if not head.startswith(_OLE2_MAGIC):
            raise ValueError(
                f"File does not have a valid legacy Microsoft Office signature for '{ext}'."
            )
    elif ext in {".txt", ".csv"}:
        sample = bytes(raw_bytes[:65536])
        if b"\x00" in sample:
            raise ValueError("Binary content is not allowed in plain-text or CSV attachments.")
        try:
            sample.decode("utf-8")
        except UnicodeDecodeError:
            # Allow clean Latin-1 text only if free of suspicious binary control bytes
            ctrl_count = sum(1 for b in sample if b < 32 and b not in (9, 10, 13))
            if sample and (ctrl_count / len(sample)) > 0.02:
                raise ValueError("Plain-text/CSV file appears to contain binary data.")

    # Return server-determined canonical MIME type rather than untrusted browser input
    _ = declared_mime
    return EXTENSION_TO_CANONICAL_MIME[ext]


def estimate_mime_size_bytes(
    *,
    body_text_bytes: int = 0,
    body_html_bytes: int = 0,
    attachment_sizes: list[int] | tuple[int, ...] = (),
    header_overhead_bytes: int = 1024,
) -> dict:
    """Estimate RFC 5322 MIME byte size accounting for base64 (4/3) expansion and framing."""
    raw_attachments = sum(max(0, int(size or 0)) for size in attachment_sizes)
    # Each attachment expands ~4/3 in base64 plus CRLF line wraps every 76 chars (~2/76) + part headers
    encoded_attachments = sum(
        int(math.ceil(max(0, int(size or 0)) / 3.0) * 4 * 1.03) + 320
        for size in attachment_sizes
    )
    body_encoded = max(0, int(body_text_bytes or 0)) + max(0, int(body_html_bytes or 0))
    if body_html_bytes > 0:
        body_encoded += 512  # multipart/alternative wrapper + HTML boilerplate
    estimated_mime_bytes = header_overhead_bytes + body_encoded + encoded_attachments
    estimated_base64url_bytes = int(math.ceil(estimated_mime_bytes / 3.0) * 4)
    return {
        "raw_attachments_bytes": raw_attachments,
        "estimated_mime_bytes": estimated_mime_bytes,
        "estimated_base64url_bytes": estimated_base64url_bytes,
    }


def validate_base64url_payload(encoded: str) -> bool:
    """Verify that a Gmail API `raw` string uses valid unpadded/padded URL-safe base64."""
    if not encoded or not isinstance(encoded, str):
        return False
    stripped = encoded.rstrip("=")
    if not _BASE64URL_RE.match(stripped):
        return False
    try:
        padding = "=" * ((4 - len(stripped) % 4) % 4)
        base64.urlsafe_b64decode((stripped + padding).encode("ascii"))
        return True
    except Exception:
        return False


def _sanitize_subject(raw_subject: str | None) -> str:
    if raw_subject is None:
        return ""
    if not isinstance(raw_subject, str):
        raise ValueError("Email subject must be a string.")
    if contains_header_injection(raw_subject):
        raise ValueError("Email subject cannot contain newline or control characters.")
    cleaned = raw_subject.strip()
    if len(cleaned) > MAX_SUBJECT_LENGTH:
        raise ValueError(f"Email subject cannot exceed {MAX_SUBJECT_LENGTH} characters.")
    return cleaned


def _sanitize_display_name(raw_name: str | None) -> str:
    if not raw_name or not isinstance(raw_name, str):
        return ""
    cleaned = _CTRL_OR_CRLF_RE.sub(" ", raw_name).strip()
    return cleaned[:128]


def _wrap_html_document(clean_html_fragment: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        "<html>\n"
        "<head><meta charset=\"utf-8\"></head>\n"
        f"<body>{clean_html_fragment}</body>\n"
        "</html>"
    )


def _make_body_snippet(plain_text: str, max_length: int = 180) -> str:
    collapsed = re.sub(r"\s+", " ", (plain_text or "")).strip()
    if len(collapsed) <= max_length:
        return collapsed
    return f"{collapsed[: max_length - 3].rstrip()}..."


class GmailMessageBuilder:
    """Builds validated, RFC 5322 compliant, UTF-8 safe MIME messages for Gmail API v1."""

    def __init__(
        self,
        *,
        max_raw_message_bytes: int = GMAIL_DEFAULT_MAX_RAW_MESSAGE_BYTES,
        max_recipients_per_field: int = GMAIL_DEFAULT_MAX_RECIPIENTS_PER_FIELD,
        max_total_recipients: int = GMAIL_DEFAULT_MAX_TOTAL_RECIPIENTS,
        max_attachments: int = GMAIL_DEFAULT_MAX_ATTACHMENTS,
        max_file_size_bytes: int = GMAIL_DEFAULT_MAX_FILE_SIZE_BYTES,
    ):
        self.max_raw_message_bytes = int(max_raw_message_bytes)
        self.max_recipients_per_field = int(max_recipients_per_field)
        self.max_total_recipients = int(max_total_recipients)
        self.max_attachments = int(max_attachments)
        self.max_file_size_bytes = int(max_file_size_bytes)

    def build(
        self,
        *,
        sender_email: str,
        sender_name: str = "",
        to_recipients: list[str] | tuple[str, ...] | None = None,
        cc_recipients: list[str] | tuple[str, ...] | None = None,
        bcc_recipients: list[str] | tuple[str, ...] | None = None,
        subject: str = "",
        body_html: str = "",
        body_text: str = "",
        attachments: list[OutgoingAttachmentPayload] | tuple[OutgoingAttachmentPayload, ...] = (),
        rfc_message_id: str | None = None,
        sent_at: datetime | None = None,
    ) -> BuiltMimeMessage:
        """Validate all fields, sanitize HTML, construct MIME, base64url-encode, and check size."""
        verified_sender = normalize_and_validate_email(sender_email)
        safe_sender_name = _sanitize_display_name(sender_name)

        recipient_result = validate_and_normalize_recipients(
            to_recipients,
            cc_recipients,
            bcc_recipients,
            max_per_field=self.max_recipients_per_field,
            max_total=self.max_total_recipients,
            require_at_least_one=True,
        )
        to_list = recipient_result["to_recipients"]
        cc_list = recipient_result["cc_recipients"]
        bcc_list = recipient_result["bcc_recipients"]
        duplicate_notices = recipient_result["duplicate_notices"]

        clean_subject = _sanitize_subject(subject)

        # Sanitize HTML strictly and derive readable plain-text fallback
        clean_html = ""
        extracted_text = ""
        if body_html and isinstance(body_html, str) and body_html.strip():
            clean_html, extracted_text, _, _ = sanitize_email_html(body_html)

        explicit_text = (
            body_text.replace("\r\n", "\n").replace("\r", "\n").strip()
            if isinstance(body_text, str)
            else ""
        )
        effective_plain = explicit_text or extracted_text
        has_html = bool(clean_html)

        attachment_list = list(attachments or [])
        if len(attachment_list) > self.max_attachments:
            raise ValueError(
                f"You can attach at most {self.max_attachments} files per email."
            )

        if not effective_plain and not has_html and not attachment_list:
            raise ValueError("Write an email message or attach a file before sending.")

        # Validate every attachment name, size, and real magic-byte signature
        verified_attachments: list[tuple[OutgoingAttachmentPayload, str, str]] = []
        for att in attachment_list:
            safe_name, ext_lower = sanitize_attachment_filename(att.filename)
            content_bytes = att.content_bytes
            if not isinstance(content_bytes, (bytes, bytearray)) or len(content_bytes) == 0:
                raise ValueError(f"Attachment '{safe_name}' is empty and cannot be sent.")
            if len(content_bytes) > self.max_file_size_bytes:
                max_mb = self.max_file_size_bytes // (1024 * 1024)
                raise ValueError(
                    f"Attachment '{safe_name}' exceeds the maximum file size of {max_mb} MB."
                )
            canonical_mime = inspect_outgoing_file_signature(
                bytes(content_bytes), ext_lower, declared_mime=att.content_type
            )
            verified_attachments.append((att, safe_name, canonical_mime))

        # Construct RFC 5322 EmailMessage with SMTP CRLF line endings & automatic RFC 2047/2231 UTF-8
        msg = EmailMessage(policy=SMTP)
        sender_local, sender_domain = verified_sender.rsplit("@", 1)
        msg["From"] = (
            Address(display_name=safe_sender_name, username=sender_local, domain=sender_domain)
            if safe_sender_name
            else verified_sender
        )
        if to_list:
            msg["To"] = ", ".join(to_list)
        if cc_list:
            msg["Cc"] = ", ".join(cc_list)
        if bcc_list:
            # Gmail API uses the Bcc header for delivery routing and strips it from delivered
            # copies sent to To/CC recipients. Never log or expose BCC to non-owners.
            msg["Bcc"] = ", ".join(bcc_list)

        msg["Subject"] = clean_subject or "(No subject)"
        msg_dt = sent_at or datetime.now(timezone.utc)
        if msg_dt.tzinfo is None:
            msg_dt = msg_dt.replace(tzinfo=timezone.utc)
        msg["Date"] = format_datetime(msg_dt)

        final_message_id = rfc_message_id or generate_rfc_message_id(sender_email=verified_sender)
        if contains_header_injection(final_message_id) or not (
            final_message_id.startswith("<") and final_message_id.endswith(">")
        ):
            raise ValueError("Invalid RFC 5322 Message-ID header.")
        msg["Message-ID"] = final_message_id

        # Build body (plain-text only or multipart/alternative plain + sanitized HTML)
        msg.set_content(effective_plain or "", subtype="plain", charset="utf-8")
        if has_html:
            msg.add_alternative(
                _wrap_html_document(clean_html),
                subtype="html",
                charset="utf-8",
            )

        # Attach files (automatically promotes payload to multipart/mixed when present)
        attachment_metadata: list[dict] = []
        for att, safe_name, canonical_mime in verified_attachments:
            maintype, subtype = canonical_mime.split("/", 1)
            msg.add_attachment(
                bytes(att.content_bytes),
                maintype=maintype,
                subtype=subtype,
                filename=safe_name,
            )
            attachment_metadata.append(
                {
                    "id": str(att.attachment_id),
                    "filename": safe_name,
                    "content_type": canonical_mime,
                    "file_size": len(att.content_bytes),
                    "source": att.source,
                }
            )

        raw_bytes = msg.as_bytes(policy=SMTP)
        mime_size = len(raw_bytes)
        if mime_size > self.max_raw_message_bytes:
            limit_mb = self.max_raw_message_bytes / (1024 * 1024)
            actual_mb = mime_size / (1024 * 1024)
            raise ValueError(
                f"Total encoded email size ({actual_mb:.1f} MB after MIME/base64 encoding) exceeds "
                f"Gmail's {limit_mb:.0f} MB limit. Remove or compress attachments and try again."
            )

        raw_base64url = base64.urlsafe_b64encode(raw_bytes).decode("ascii").rstrip("=")
        snippet = _make_body_snippet(effective_plain)

        return BuiltMimeMessage(
            raw_bytes=raw_bytes,
            raw_base64url=raw_base64url,
            mime_size_bytes=mime_size,
            base64url_size_bytes=len(raw_base64url),
            rfc_message_id=final_message_id,
            sender_email=verified_sender,
            to_recipients=to_list,
            cc_recipients=cc_list,
            bcc_recipients=bcc_list,
            duplicate_notices=duplicate_notices,
            subject=clean_subject,
            body_text=effective_plain,
            body_html=clean_html,
            body_preview_snippet=snippet,
            has_html_body=has_html,
            has_attachments=bool(attachment_metadata),
            attachment_metadata=attachment_metadata,
            content_type_top=msg.get_content_type(),
        )
