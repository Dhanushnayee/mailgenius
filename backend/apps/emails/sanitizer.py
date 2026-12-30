"""Strict allowlist HTML email sanitizer and plain-text extractor.

Strips all executable content (<script>, <style>, <iframe>, <object>, <embed>, <svg>,
<form>, event handlers, javascript:/vbscript:/data: URLs, and unsafe CSS expressions)
while preserving clean rich-text formatting produced by the MailGenius AI editor.
"""

import html
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = frozenset(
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
        "mark",
        "h1",
        "h2",
        "h3",
        "h4",
        "ul",
        "ol",
        "li",
        "blockquote",
        "hr",
        "a",
        "pre",
        "code",
    }
)

VOID_TAGS = frozenset({"br", "hr"})

DROP_CONTENT_TAGS = frozenset(
    {
        "script",
        "style",
        "iframe",
        "object",
        "embed",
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
        "meta",
        "link",
    }
)

ALLOWED_ATTRS_BY_TAG = {
    "a": frozenset({"href", "title", "target", "rel"}),
    "mark": frozenset({"data-color", "style"}),
}

GLOBAL_ALLOWED_ATTRS = frozenset({"style", "data-indent"})

SAFE_LINK_SCHEMES = frozenset({"http", "https", "mailto"})

# Strict CSS value regexes (prevent url(), expression(), @import, or arbitrary declarations)
_SAFE_COLOR_RE = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|rgb\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*\)|"
    r"rgba\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*(0|1|0?\.\d+)\s*\)|"
    r"[a-zA-Z]{3,20})$"
)
_SAFE_FONT_SIZE_RE = re.compile(r"^(\d{1,2}(\.\d{1,2})?)(px|pt|em|rem)$")
_SAFE_FONT_FAMILY_RE = re.compile(r"^[a-zA-Z0-9\s,'\"-]+$")
_SAFE_TEXT_ALIGN_RE = re.compile(r"^(left|right|center|justify)$")
_SAFE_INDENT_LEN_RE = re.compile(r"^\d{1,3}(px|em|rem)$")
_SAFE_INT_RE = re.compile(r"^[0-8]$")


def sanitize_url(raw_url):
    """Allow only http, https, and mailto hyperlinks; reject javascript:, data:, etc."""
    if not raw_url or not isinstance(raw_url, str):
        return ""
    cleaned = raw_url.strip()
    # Strip control characters and whitespace tricks (e.g. "java\tscript:")
    normalized_probe = re.sub(r"[\x00-\x20\x7f]+", "", cleaned)
    parsed = urlparse(normalized_probe)
    if parsed.scheme.lower() not in SAFE_LINK_SCHEMES:
        return ""
    return cleaned


def sanitize_style_attribute(raw_style):
    """Filter inline CSS down to a strict allowlist of safe email-formatting properties."""
    if not raw_style or not isinstance(raw_style, str):
        return ""

    lowered_raw = raw_style.lower()
    if "expression" in lowered_raw or "url(" in lowered_raw or "javascript:" in lowered_raw:
        return ""

    safe_parts = []
    for declaration in raw_style.split(";"):
        if ":" not in declaration:
            continue
        prop, val = declaration.split(":", 1)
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
        elif prop in ("margin-left", "padding-left") and _SAFE_INDENT_LEN_RE.match(val):
            safe_parts.append(f"{prop}: {val}")

    return "; ".join(safe_parts)


class _AllowlistEmailHTMLSanitizer(HTMLParser):
    """Streaming HTML allowlist serializer preventing XSS and script injection."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.drop_depth = 0
        self.open_tags = []

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if self.drop_depth > 0:
            if tag_lower in DROP_CONTENT_TAGS:
                self.drop_depth += 1
            return

        if tag_lower in DROP_CONTENT_TAGS:
            self.drop_depth = 1
            return

        if tag_lower not in ALLOWED_TAGS:
            return

        allowed_attrs = GLOBAL_ALLOWED_ATTRS | ALLOWED_ATTRS_BY_TAG.get(tag_lower, frozenset())
        cleaned_attrs = {}

        for attr_name, attr_val in attrs:
            if not attr_name:
                continue
            key = attr_name.lower().strip()
            if key.startswith("on") or key not in allowed_attrs:
                continue
            val = (attr_val or "").strip()

            if key == "href" and tag_lower == "a":
                safe_href = sanitize_url(val)
                if safe_href:
                    cleaned_attrs["href"] = safe_href
            elif key == "target" and tag_lower == "a":
                if val == "_blank":
                    cleaned_attrs["target"] = "_blank"
            elif key == "rel" and tag_lower == "a":
                continue  # Enforced below when href is present
            elif key == "title":
                if val:
                    cleaned_attrs["title"] = val[:200]
            elif key == "style":
                safe_style = sanitize_style_attribute(val)
                if safe_style:
                    cleaned_attrs["style"] = safe_style
            elif key == "data-color" and tag_lower == "mark":
                if _SAFE_COLOR_RE.match(val):
                    cleaned_attrs["data-color"] = val
            elif key == "data-indent":
                if _SAFE_INT_RE.match(val):
                    cleaned_attrs["data-indent"] = val

        if tag_lower == "a" and "href" in cleaned_attrs:
            cleaned_attrs["rel"] = "noopener noreferrer"
            if "target" not in cleaned_attrs:
                cleaned_attrs["target"] = "_blank"

        attr_str = "".join(
            f' {k}="{html.escape(v, quote=True)}"' for k, v in cleaned_attrs.items()
        )
        if tag_lower in VOID_TAGS:
            self.output.append(f"<{tag_lower}{attr_str}>")
        else:
            self.output.append(f"<{tag_lower}{attr_str}>")
            self.open_tags.append(tag_lower)

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if self.drop_depth > 0:
            if tag_lower in DROP_CONTENT_TAGS:
                self.drop_depth -= 1
            return

        if tag_lower not in ALLOWED_TAGS or tag_lower in VOID_TAGS:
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

    def get_sanitized_html(self):
        while self.open_tags:
            self.output.append(f"</{self.open_tags.pop()}>")
        return "".join(self.output).strip()


class _PlainTextExtractor(HTMLParser):
    """Derive readable plain-text body from already-sanitized HTML."""

    _BLOCK_TAGS = frozenset(
        {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "blockquote", "hr", "pre"}
    )

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower == "br":
            self.parts.append("\n")
        elif tag_lower == "li":
            self.parts.append("\n• ")
        elif tag_lower == "hr":
            self.parts.append("\n---\n")

    def handle_endtag(self, tag):
        if tag.lower() in self._BLOCK_TAGS and tag.lower() != "br":
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        raw = "".join(self.parts)
        # Collapse excessive blank lines while preserving natural paragraph breaks
        lines = [line.strip() for line in raw.splitlines()]
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def sanitize_email_html(raw_html):
    """Sanitize raw editor HTML and return (clean_html, plain_text, word_count, char_count)."""
    if not raw_html or not isinstance(raw_html, str):
        return "", "", 0, 0

    sanitizer = _AllowlistEmailHTMLSanitizer()
    sanitizer.feed(raw_html)
    sanitizer.close()
    clean_html = sanitizer.get_sanitized_html()

    extractor = _PlainTextExtractor()
    extractor.feed(clean_html)
    extractor.close()
    plain_text = extractor.get_text()

    words = [token for token in re.split(r"\s+", plain_text) if token] if plain_text else []
    word_count = len(words)
    char_count = len(plain_text)

    if not plain_text and clean_html in ("<p></p>", "<p><br></p>", "<br>"):
        return "", "", 0, 0

    return clean_html, plain_text, word_count, char_count
