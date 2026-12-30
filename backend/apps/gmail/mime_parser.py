"""Safe Gmail MIME parser, base64url decoder, header normalizer, and HTML sanitizer.

Zero Django imports so all MIME parsing, encoding fallback, attachment metadata extraction,
and XSS/remote-image sanitization can be deterministically unit-tested with Python's stdlib.
"""

from __future__ import annotations

import base64
import html
import quopri
import re
from datetime import datetime, timezone
from email.header import decode_header
from email.utils import getaddresses, parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlparse

MAX_MIME_DEPTH = 12
MAX_BODY_CHARS = 250_000
MAX_SNIPPET_CHARS = 400

# Allowlist for safe read-only email display (blocks script, style, iframe, form, svg, img)
GMAIL_ALLOWED_TAGS = frozenset(
    {
        "p",
        "br",
        "div",
        "span",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "del",
        "strike",
        "small",
        "sub",
        "sup",
        "mark",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ul",
        "ol",
        "li",
        "blockquote",
        "hr",
        "a",
        "pre",
        "code",
        "table",
        "thead",
        "tbody",
        "tfoot",
        "tr",
        "th",
        "td",
    }
)

GMAIL_VOID_TAGS = frozenset({"br", "hr"})

GMAIL_DROP_CONTENT_TAGS = frozenset(
    {
        "script",
        "style",
        "iframe",
        "frame",
        "frameset",
        "object",
        "embed",
        "applet",
        "svg",
        "math",
        "template",
        "noscript",
        "form",
        "textarea",
        "button",
        "select",
        "option",
        "input",
        "head",
        "title",
        "meta",
        "link",
        "base",
        "audio",
        "video",
        "source",
        "canvas",
    }
)

GMAIL_ALLOWED_ATTRS_BY_TAG = {
    "a": frozenset({"href", "title", "target", "rel"}),
    "td": frozenset({"colspan", "rowspan"}),
    "th": frozenset({"colspan", "rowspan"}),
}
GMAIL_GLOBAL_ALLOWED_ATTRS = frozenset({"style"})
GMAIL_SAFE_LINK_SCHEMES = frozenset({"http", "https", "mailto"})

_SAFE_COLOR_RE = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|rgb\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*\)|"
    r"rgba\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*(0|1|0?\.\d+)\s*\)|"
    r"[a-zA-Z]{3,20})$"
)
_SAFE_FONT_SIZE_RE = re.compile(r"^(\d{1,2}(\.\d{1,2})?)(px|pt|em|rem|%)$")
_SAFE_FONT_FAMILY_RE = re.compile(r"^[a-zA-Z0-9\s,'\"-]+$")
_SAFE_TEXT_ALIGN_RE = re.compile(r"^(left|right|center|justify)$")
_SAFE_SPACING_RE = re.compile(r"^\d{1,3}(px|em|rem)$")
_SAFE_SPAN_INT_RE = re.compile(r"^[1-9]\d?$")
_REMOTE_IMG_SCHEME_RE = re.compile(r"^\s*https?://", re.IGNORECASE)


def decode_base64url_bytes(encoded: str | None) -> bytes:
    """Safely decode Gmail API base64url-encoded strings with automatic padding."""
    if not encoded or not isinstance(encoded, str):
        return b""
    cleaned = re.sub(r"\s+", "", encoded)
    if not cleaned:
        return b""
    padding = (-len(cleaned)) % 4
    padded = cleaned + ("=" * padding)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii", errors="ignore"))
    except Exception:
        try:
            return base64.b64decode(padded.encode("ascii", errors="ignore"))
        except Exception:
            return b""


def decode_mime_text(
    raw_b64_data: str | None,
    *,
    charset: str = "utf-8",
    transfer_encoding: str = "",
) -> str:
    """Decode base64url Gmail body payload honoring charset and transfer encoding safely."""
    raw_bytes = decode_base64url_bytes(raw_b64_data)
    if not raw_bytes:
        return ""

    enc = str(transfer_encoding or "").strip().lower()
    if enc == "quoted-printable":
        try:
            raw_bytes = quopri.decodestring(raw_bytes)
        except Exception:
            pass

    target_charset = (charset or "utf-8").strip().strip("\"'") or "utf-8"
    for candidate in (target_charset, "utf-8", "latin-1"):
        try:
            text = raw_bytes.decode(candidate, errors="replace")
            return text[:MAX_BODY_CHARS]
        except LookupError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")[:MAX_BODY_CHARS]


def decode_rfc_header_value(raw_value: str | None) -> str:
    """Decode RFC 2047 encoded email headers (e.g. =?UTF-8?B?...?=) cleanly."""
    if not raw_value or not isinstance(raw_value, str):
        return ""
    try:
        chunks = decode_header(raw_value)
    except Exception:
        return raw_value.strip()

    parts: list[str] = []
    for chunk, charset in chunks:
        if isinstance(chunk, bytes):
            enc = (charset or "utf-8").strip() or "utf-8"
            try:
                parts.append(chunk.decode(enc, errors="replace"))
            except LookupError:
                parts.append(chunk.decode("utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return re.sub(r"[\r\n]+", " ", "".join(parts)).strip()


def parse_address_header(raw_value: str | None) -> list[dict]:
    """Parse From/To/Cc/Bcc header into normalized `[{name, email}]` entries."""
    decoded = decode_rfc_header_value(raw_value)
    if not decoded:
        return []
    pairs = getaddresses([decoded])
    normalized: list[dict] = []
    seen_emails: set[str] = set()
    for display_name, email_addr in pairs:
        email_clean = str(email_addr or "").strip().lower()[:254]
        name_clean = str(display_name or "").strip().strip('"')[:160]
        if not email_clean and not name_clean:
            continue
        dedupe_key = email_clean or name_clean.lower()
        if dedupe_key in seen_emails:
            continue
        seen_emails.add(dedupe_key)
        normalized.append({"name": name_clean, "email": email_clean})
    return normalized


def parse_email_date_header(raw_value: str | None) -> datetime | None:
    """Parse RFC 2822 Date header into timezone-aware UTC datetime, or None if malformed."""
    decoded = decode_rfc_header_value(raw_value)
    if not decoded:
        return None
    try:
        dt = parsedate_to_datetime(decoded)
    except (TypeError, ValueError, IndexError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_charset_from_content_type(content_type_header: str) -> str:
    match = re.search(r'charset\s*=\s*"?([^";\s]+)"?', str(content_type_header or ""), re.IGNORECASE)
    return match.group(1).strip() if match else "utf-8"


def _sanitize_gmail_url(raw_url: str | None) -> str:
    if not raw_url or not isinstance(raw_url, str):
        return ""
    cleaned = raw_url.strip()
    probe = re.sub(r"[\x00-\x20\x7f]+", "", cleaned)
    parsed = urlparse(probe)
    if parsed.scheme.lower() not in GMAIL_SAFE_LINK_SCHEMES:
        return ""
    return cleaned


def _sanitize_gmail_style(raw_style: str | None) -> str:
    if not raw_style or not isinstance(raw_style, str):
        return ""
    lowered = raw_style.lower()
    if any(bad in lowered for bad in ("expression", "url(", "javascript:", "vbscript:", "@import")):
        return ""
    safe_parts: list[str] = []
    for decl in raw_style.split(";"):
        if ":" not in decl:
            continue
        prop, val = decl.split(":", 1)
        prop = prop.strip().lower()
        val = val.strip()
        if not val:
            continue
        if prop in ("color", "background-color") and _SAFE_COLOR_RE.match(val):
            safe_parts.append(f"{prop}: {val}")
        elif prop == "font-size" and _SAFE_FONT_SIZE_RE.match(val):
            safe_parts.append(f"font-size: {val}")
        elif prop == "font-family" and _SAFE_FONT_FAMILY_RE.match(val) and len(val) <= 100:
            safe_parts.append(f"font-family: {val}")
        elif prop == "text-align" and _SAFE_TEXT_ALIGN_RE.match(val.lower()):
            safe_parts.append(f"text-align: {val.lower()}")
        elif prop in ("margin-left", "padding-left", "padding-top", "padding-bottom") and _SAFE_SPACING_RE.match(val):
            safe_parts.append(f"{prop}: {val}")
    return "; ".join(safe_parts)


class _GmailHTMLSanitizer(HTMLParser):
    """Strict allowlist HTML sanitizer for external untrusted Gmail email HTML.

    Blocks scripts, forms, iframes, SVGs, event handlers, unsafe URL schemes,
    and strips `<img>` tags (counting blocked remote images so tracking pixels
    never load automatically).
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output: list[str] = []
        self.drop_depth = 0
        self.open_tags: list[str] = []
        self.blocked_remote_images_count = 0

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if self.drop_depth > 0:
            if tag_lower in GMAIL_DROP_CONTENT_TAGS:
                self.drop_depth += 1
            return

        if tag_lower in GMAIL_DROP_CONTENT_TAGS:
            self.drop_depth = 1
            return

        if tag_lower == "img":
            for attr_name, attr_val in attrs:
                if attr_name and attr_name.lower().strip() == "src":
                    if _REMOTE_IMG_SCHEME_RE.match(str(attr_val or "")):
                        self.blocked_remote_images_count += 1
                    break
            return

        if tag_lower not in GMAIL_ALLOWED_TAGS:
            return

        allowed_attrs = GMAIL_GLOBAL_ALLOWED_ATTRS | GMAIL_ALLOWED_ATTRS_BY_TAG.get(
            tag_lower, frozenset()
        )
        cleaned_attrs: dict[str, str] = {}
        for attr_name, attr_val in attrs:
            if not attr_name:
                continue
            key = attr_name.lower().strip()
            if key.startswith("on") or key not in allowed_attrs:
                continue
            val = (attr_val or "").strip()

            if key == "href" and tag_lower == "a":
                safe_href = _sanitize_gmail_url(val)
                if safe_href:
                    cleaned_attrs["href"] = safe_href
            elif key == "title":
                if val:
                    cleaned_attrs["title"] = val[:200]
            elif key == "style":
                safe_style = _sanitize_gmail_style(val)
                if safe_style:
                    cleaned_attrs["style"] = safe_style
            elif key in ("colspan", "rowspan") and tag_lower in ("td", "th"):
                if _SAFE_SPAN_INT_RE.match(val):
                    cleaned_attrs[key] = val

        if tag_lower == "a" and "href" in cleaned_attrs:
            cleaned_attrs["target"] = "_blank"
            cleaned_attrs["rel"] = "noopener noreferrer"

        attr_str = "".join(
            f' {k}="{html.escape(v, quote=True)}"' for k, v in cleaned_attrs.items()
        )
        self.output.append(f"<{tag_lower}{attr_str}>")
        if tag_lower not in GMAIL_VOID_TAGS:
            self.open_tags.append(tag_lower)

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if self.drop_depth > 0:
            if tag_lower in GMAIL_DROP_CONTENT_TAGS:
                self.drop_depth -= 1
            return

        if tag_lower not in GMAIL_ALLOWED_TAGS or tag_lower in GMAIL_VOID_TAGS:
            return

        if tag_lower in self.open_tags:
            while self.open_tags:
                top = self.open_tags.pop()
                self.output.append(f"</{top}>")
                if top == tag_lower:
                    break

    def handle_data(self, data):
        if self.drop_depth > 0:
            return
        self.output.append(html.escape(data, quote=False))

    def get_result(self) -> tuple[str, int]:
        while self.open_tags:
            self.output.append(f"</{self.open_tags.pop()}>")
        return "".join(self.output).strip()[:MAX_BODY_CHARS], self.blocked_remote_images_count


class _PlainTextFromSanitizedHTML(HTMLParser):
    """Extract readable plain text from sanitized HTML as a reliable fallback."""

    _BLOCK_TAGS = frozenset(
        {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "hr", "pre", "tr"}
    )

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t == "br":
            self.parts.append("\n")
        elif t == "li":
            self.parts.append("\n- ")
        elif t == "hr":
            self.parts.append("\n---\n")

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in self._BLOCK_TAGS and t != "br":
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self.parts)
        lines = [line.strip() for line in raw.splitlines()]
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()[:MAX_BODY_CHARS]


def sanitize_gmail_html(raw_html: str | None) -> tuple[str, str, int]:
    """Sanitize untrusted Gmail HTML and return `(clean_html, plain_text_fallback, blocked_remote_images_count)`."""
    if not raw_html or not isinstance(raw_html, str):
        return "", "", 0

    sanitizer = _GmailHTMLSanitizer()
    sanitizer.feed(raw_html[:MAX_BODY_CHARS])
    sanitizer.close()
    clean_html, blocked_images = sanitizer.get_result()

    extractor = _PlainTextFromSanitizedHTML()
    extractor.feed(clean_html)
    extractor.close()
    plain_text = extractor.get_text()

    return clean_html, plain_text, blocked_images


def _walk_mime_payload(
    part: dict,
    *,
    plain_parts: list[str],
    html_parts: list[str],
    attachments: list[dict],
    depth: int = 0,
) -> None:
    if not isinstance(part, dict) or depth > MAX_MIME_DEPTH:
        return

    mime_type = str(part.get("mimeType") or "").strip().lower()
    filename = decode_rfc_header_value(part.get("filename") or "")
    body = part.get("body") if isinstance(part.get("body"), dict) else {}

    headers_map: dict[str, str] = {}
    for h in part.get("headers") or []:
        if isinstance(h, dict) and h.get("name"):
            headers_map[str(h["name"]).strip().lower()] = str(h.get("value") or "")

    disposition = headers_map.get("content-disposition", "").lower()
    transfer_encoding = headers_map.get("content-transfer-encoding", "")
    content_type_header = headers_map.get("content-type", mime_type)
    charset = _extract_charset_from_content_type(content_type_header)

    attachment_id = str(body.get("attachmentId") or "").strip()
    is_attachment_part = bool(
        filename
        or attachment_id
        or disposition.startswith("attachment")
    )

    if is_attachment_part and mime_type not in {"multipart/mixed", "multipart/alternative", "multipart/related"}:
        attachments.append(
            {
                "filename": (filename or "attachment")[:255],
                "mime_type": (mime_type or "application/octet-stream")[:128],
                "size_bytes": max(0, int(body.get("size") or 0)),
                "is_inline": disposition.startswith("inline") or bool(headers_map.get("content-id")),
            }
        )
        # Do not return early if a multipart somehow carried a filename; return for leaf attachments
        if not part.get("parts"):
            return

    if mime_type == "text/plain" and body.get("data"):
        decoded = decode_mime_text(
            body.get("data"),
            charset=charset,
            transfer_encoding=transfer_encoding,
        )
        if decoded:
            plain_parts.append(decoded)
    elif mime_type == "text/html" and body.get("data"):
        decoded = decode_mime_text(
            body.get("data"),
            charset=charset,
            transfer_encoding=transfer_encoding,
        )
        if decoded:
            html_parts.append(decoded)

    for child in part.get("parts") or []:
        _walk_mime_payload(
            child,
            plain_parts=plain_parts,
            html_parts=html_parts,
            attachments=attachments,
            depth=depth + 1,
        )


def parse_gmail_message_payload(raw_message: dict) -> dict:
    """Normalize a raw Gmail API v1 message resource into safe structured fields.

    - Never persists raw payloads.
    - Sanitizes HTML and blocks remote images.
    - Always produces a readable `body_text` fallback.
    """
    msg = raw_message if isinstance(raw_message, dict) else {}
    payload = msg.get("payload") if isinstance(msg.get("payload"), dict) else {}

    headers_map: dict[str, str] = {}
    for h in payload.get("headers") or []:
        if isinstance(h, dict) and h.get("name"):
            name = str(h["name"]).strip().lower()
            if name not in headers_map:
                headers_map[name] = str(h.get("value") or "")

    subject = decode_rfc_header_value(headers_map.get("subject"))[:255]
    from_list = parse_address_header(headers_map.get("from"))
    sender_name = from_list[0]["name"] if from_list else ""
    sender_email = from_list[0]["email"] if from_list else ""
    to_list = parse_address_header(headers_map.get("to"))
    cc_list = parse_address_header(headers_map.get("cc"))
    bcc_list = parse_address_header(headers_map.get("bcc"))
    sent_at = parse_email_date_header(headers_map.get("date"))

    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict] = []
    _walk_mime_payload(
        payload,
        plain_parts=plain_parts,
        html_parts=html_parts,
        attachments=attachments,
        depth=0,
    )

    raw_html_combined = "\n".join(html_parts).strip()
    clean_html, html_plain_fallback, blocked_images = sanitize_gmail_html(raw_html_combined)

    raw_plain_combined = "\n\n".join(part.strip() for part in plain_parts if part.strip()).strip()
    body_text = (raw_plain_combined or html_plain_fallback)[:MAX_BODY_CHARS]

    raw_snippet = html.unescape(str(msg.get("snippet") or "")).strip()
    snippet = (raw_snippet or body_text[:200]).replace("\r", " ").replace("\n", " ")[:MAX_SNIPPET_CHARS]

    label_ids = [
        str(lid).strip()
        for lid in (msg.get("labelIds") or [])
        if str(lid).strip()
    ]
    label_set = set(label_ids)

    non_inline_attachments = [a for a in attachments if not a.get("is_inline")]
    has_attachments = len(non_inline_attachments) > 0 or len(attachments) > 0

    return {
        "gmail_message_id": str(msg.get("id") or "").strip(),
        "gmail_thread_id": str(msg.get("threadId") or "").strip(),
        "subject": subject,
        "sender_name": sender_name[:160],
        "sender_email": sender_email[:254],
        "recipient_metadata": to_list,
        "cc_metadata": cc_list,
        "bcc_metadata": bcc_list,
        "snippet": snippet,
        "body_text": body_text,
        "body_html": clean_html,
        "sent_at": sent_at,
        "internal_date_raw": msg.get("internalDate"),
        "label_ids": label_ids,
        "is_unread": "UNREAD" in label_set,
        "is_starred": "STARRED" in label_set,
        "is_important": "IMPORTANT" in label_set,
        "is_draft": "DRAFT" in label_set,
        "has_attachments": has_attachments,
        "attachment_metadata": attachments[:30],
        "blocked_remote_images_count": blocked_images,
        "provider_payload_metadata": {
            "size_estimate": int(msg.get("sizeEstimate") or 0),
            "history_id": str(msg.get("historyId") or "").strip()[:64],
            "rfc_message_id": decode_rfc_header_value(headers_map.get("message-id"))[:255],
        },
    }
