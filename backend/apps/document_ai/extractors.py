"""Pure-Python secure file validation and multi-format text extraction engine.

Supports:
- TXT, CSV (UTF-8 / Latin-1 fallback with binary NUL rejection)
- DOCX (stdlib zipfile + ElementTree with ZIP-bomb & XXE/DOCTYPE blocking)
- XLSX (stdlib zipfile + ElementTree reading sharedStrings & sheets safely)
- PDF (uses optional `pypdf` when installed; otherwise clean stdlib parser extracting
  uncompressed & FlateDecode text streams, accurately detecting encrypted PDFs and
  scanned image-only / low-text PDFs as `ocr_required` without EVER fabricating text)
- Audio validation for optional server-side transcription
"""

from dataclasses import dataclass, field
import csv
import hashlib
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET
import zipfile
import zlib

from apps.document_ai.constants import (
    AUDIO_ALLOWED_EXTENSIONS,
    BLOCKED_DANGEROUS_EXTENSIONS,
    CANONICAL_AUDIO_MIME_BY_EXT,
    CANONICAL_MIME_BY_EXT,
    DOCUMENT_ALLOWED_EXTENSIONS,
    DOCUMENT_ALLOWED_MIME_TYPES,
    OCR_LIMITATION_MESSAGE,
    OOXML_MAX_ENTRIES,
    OOXML_MAX_UNCOMPRESSED_BYTES,
    OOXML_MAX_XML_PART_BYTES,
    ProcessingStatus,
    RESUME_ALLOWED_EXTENSIONS,
    RESUME_ALLOWED_MIME_TYPES,
)
from apps.document_ai.exceptions import ExtractionError, FileValidationError, UnsafeFileError

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FILENAME_UNSAFE_RE = re.compile(r"[^A-Za-z0-9._\-\s()]")
_WHITESPACE_RUN_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")
_XXE_DECL_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_HTML_SNIFF_RE = re.compile(
    rb"^\s*(?:<!doctype\s+html|<html\b|<script\b|<svg\b|<\?php\b|<iframe\b)",
    re.IGNORECASE,
)

_EXECUTABLE_SIGNATURES: Tuple[Tuple[bytes, str], ...] = (
    (b"MZ", "Windows PE executable"),
    (b"\x7fELF", "ELF binary"),
    (b"\xfe\xed\xfa\xce", "Mach-O binary"),
    (b"\xfe\xed\xfa\xcf", "Mach-O 64-bit binary"),
    (b"\xcf\xfa\xed\xfe", "Mach-O little-endian binary"),
    (b"\xca\xfe\xba\xbe", "Java/Mach-O universal binary"),
    (b"#!", "Executable script shebang"),
)


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    sanitized_filename: str
    extension: str
    document_type: str
    mime_type: str
    file_size: int
    checksum: str


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    section_title: str = ""


@dataclass
class ExtractionResult:
    status: str
    text: str
    text_length: int
    page_count: int
    pages: List[ExtractedPage] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error_code: str = ""
    safe_error_message: str = ""


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(raw_name: str, *, max_length: int = 180) -> str:
    """Strictly sanitize an uploaded filename against traversal, control chars, and double extensions."""
    if not raw_name or not isinstance(raw_name, str):
        raise FileValidationError("A valid filename is required.")

    if "\x00" in raw_name:
        raise UnsafeFileError("Filename contains illegal null bytes.")

    # Reject explicit directory traversal attempts
    normalized_raw = raw_name.replace("\\", "/").strip()
    parts = [segment for segment in normalized_raw.split("/") if segment]
    if any(seg in ("..", ".") for seg in parts) or ".." in normalized_raw:
        # Allow legitimate ellipsis inside filename only if no path separators; reject `../` or `..` segments
        if any(seg == ".." for seg in normalized_raw.split("/")):
            raise UnsafeFileError("Filename contains path traversal sequences.")

    base = parts[-1] if parts else ""
    base = _CONTROL_CHARS_RE.sub("", base).strip()
    if not base or base in (".", ".."):
        raise FileValidationError("Filename cannot be empty.")

    # Check every dot-separated extension segment for disguised double extensions (e.g., resume.pdf.exe, evil.js.pdf)
    lower_segments = base.lower().split(".")
    if len(lower_segments) > 2:
        for seg in lower_segments[1:]:
            candidate = f".{seg.strip()}"
            if candidate in BLOCKED_DANGEROUS_EXTENSIONS:
                raise UnsafeFileError(
                    f"Disguised or executable file extension '{candidate}' is not allowed."
                )

    stem, ext = os.path.splitext(base)
    ext_lower = ext.lower().strip()
    if not ext_lower:
        raise FileValidationError("Uploaded file must include a valid file extension.")
    if ext_lower in BLOCKED_DANGEROUS_EXTENSIONS:
        raise UnsafeFileError(f"File extension '{ext_lower}' is blocked for security reasons.")

    safe_stem = _FILENAME_UNSAFE_RE.sub("_", stem).strip(" ._-")
    safe_stem = re.sub(r"_+", "_", safe_stem) or "document"
    max_stem = max(12, max_length - len(ext_lower))
    if len(safe_stem) > max_stem:
        safe_stem = safe_stem[:max_stem].rstrip(" ._-") or "document"

    return f"{safe_stem}{ext_lower}"


def _check_blocked_magic_bytes(data: bytes) -> None:
    head = data[:64]
    for sig, label in _EXECUTABLE_SIGNATURES:
        if head.startswith(sig):
            raise UnsafeFileError(f"Uploaded file matches a blocked signature ({label}).")
    if _HTML_SNIFF_RE.match(data[:512]):
        raise UnsafeFileError("Active HTML, SVG, or script payloads are not allowed.")


def _validate_ooxml_zip(data: bytes, *, required_entries: Tuple[str, ...], format_label: str) -> None:
    if not data.startswith(b"PK\x03\x04"):
        raise UnsafeFileError(
            f"File content does not match a valid {format_label} archive signature."
        )
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            infos = zf.infolist()
            if len(infos) > OOXML_MAX_ENTRIES:
                raise UnsafeFileError(
                    f"{format_label} archive contains too many entries ({len(infos)})."
                )
            total_uncompressed = 0
            names = set()
            for info in infos:
                name = info.filename
                if name.startswith("/") or ".." in name.replace("\\", "/").split("/"):
                    raise UnsafeFileError(f"{format_label} archive contains unsafe entry paths.")
                if info.file_size < 0:
                    raise UnsafeFileError(f"{format_label} archive metadata is invalid.")
                total_uncompressed += info.file_size
                if total_uncompressed > OOXML_MAX_UNCOMPRESSED_BYTES:
                    raise UnsafeFileError(
                        f"{format_label} archive uncompressed size exceeds security limits."
                    )
                lower_name = name.lower()
                if lower_name.endswith("vbaproject.bin"):
                    raise UnsafeFileError(
                        f"Macro-enabled {format_label} files are blocked for security reasons."
                    )
                if lower_name.endswith((".xml", ".rels")):
                    if info.file_size > OOXML_MAX_XML_PART_BYTES:
                        raise UnsafeFileError(
                            f"{format_label} XML component '{name}' exceeds security size limits."
                        )
                    sample = zf.read(info)[: min(info.file_size, 65536)]
                    if _XXE_DECL_RE.search(sample):
                        raise UnsafeFileError(
                            f"{format_label} archive contains disallowed XML DOCTYPE/ENTITY declarations."
                        )
                names.add(name)

            for req in required_entries:
                if req not in names:
                    raise FileValidationError(
                        f"Uploaded file is not a valid {format_label} document (missing {req})."
                    )
    except zipfile.BadZipFile as exc:
        raise FileValidationError(
            f"Uploaded {format_label} file is corrupted or unreadable."
        ) from exc


def validate_uploaded_file(
    *,
    filename: str,
    data: bytes,
    declared_mime: str = "",
    max_size_bytes: int,
    mode: str = "document",
) -> ValidatedUpload:
    """Validate filename, extension, size, MIME, and magic-byte signature for Resume or Document uploads."""
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FileValidationError("Uploaded file is empty.")

    raw_bytes = bytes(data)
    file_size = len(raw_bytes)
    if file_size > max_size_bytes:
        max_mb = round(max_size_bytes / (1024 * 1024), 1)
        raise FileValidationError(
            f"File size exceeds the maximum allowed limit of {max_mb:g} MB.",
            details={"max_bytes": max_size_bytes, "actual_bytes": file_size},
        )

    sanitized = sanitize_filename(filename)
    _, ext = os.path.splitext(sanitized)
    ext = ext.lower()

    allowed_exts = RESUME_ALLOWED_EXTENSIONS if mode == "resume" else DOCUMENT_ALLOWED_EXTENSIONS
    allowed_mimes = RESUME_ALLOWED_MIME_TYPES if mode == "resume" else DOCUMENT_ALLOWED_MIME_TYPES
    if ext not in allowed_exts:
        supported = ", ".join(sorted(e.lstrip(".").upper() for e in allowed_exts))
        raise FileValidationError(
            f"Unsupported file format '{ext}'. Supported formats: {supported}."
        )

    norm_mime = (declared_mime or "").split(";")[0].strip().lower()
    if norm_mime and norm_mime not in allowed_mimes[ext]:
        # Allow empty/generic MIME only when magic bytes pass below; reject obvious mismatches like text/html
        if norm_mime in ("text/html", "application/javascript", "image/svg+xml", "application/x-msdownload"):
            raise UnsafeFileError(f"Declared MIME type '{norm_mime}' is blocked.")
        if norm_mime not in ("application/octet-stream", ""):
            raise FileValidationError(
                f"MIME type '{norm_mime}' does not match file extension '{ext}'."
            )

    _check_blocked_magic_bytes(raw_bytes)

    if ext == ".pdf":
        # PDF header may be preceded by up to 1024 bytes per spec, typically starts at byte 0
        if b"%PDF-" not in raw_bytes[:1024]:
            raise UnsafeFileError("File content does not match a valid PDF signature.")
    elif ext == ".docx":
        _validate_ooxml_zip(
            raw_bytes,
            required_entries=("[Content_Types].xml", "word/document.xml"),
            format_label="DOCX",
        )
    elif ext == ".xlsx":
        _validate_ooxml_zip(
            raw_bytes,
            required_entries=("[Content_Types].xml", "xl/workbook.xml"),
            format_label="XLSX",
        )
    elif ext in (".txt", ".csv"):
        if b"\x00" in raw_bytes:
            raise UnsafeFileError(f"Binary null bytes are not allowed in {ext.upper()} files.")

    return ValidatedUpload(
        original_filename=os.path.basename(filename.replace("\\", "/")).strip()[:255] or sanitized,
        sanitized_filename=sanitized,
        extension=ext,
        document_type=ext.lstrip("."),
        mime_type=CANONICAL_MIME_BY_EXT[ext],
        file_size=file_size,
        checksum=compute_sha256(raw_bytes),
    )


def validate_uploaded_audio(
    *,
    filename: str,
    data: bytes,
    declared_mime: str = "",
    max_size_bytes: int,
) -> Dict[str, Any]:
    """Validate audio file uploads for optional server-side transcription."""
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FileValidationError("Uploaded audio file is empty.")

    raw_bytes = bytes(data)
    if len(raw_bytes) > max_size_bytes:
        max_mb = round(max_size_bytes / (1024 * 1024), 1)
        raise FileValidationError(
            f"Audio file exceeds the maximum allowed limit of {max_mb:g} MB."
        )

    sanitized = sanitize_filename(filename)
    _, ext = os.path.splitext(sanitized)
    ext = ext.lower()
    if ext not in AUDIO_ALLOWED_EXTENSIONS:
        supported = ", ".join(sorted(e.lstrip(".").upper() for e in AUDIO_ALLOWED_EXTENSIONS))
        raise FileValidationError(
            f"Unsupported audio format '{ext}'. Supported formats: {supported}."
        )

    _check_blocked_magic_bytes(raw_bytes)

    # Check common container magic headers
    head = raw_bytes[:16]
    valid_sig = (
        (ext == ".webm" and head.startswith(b"\x1a\x45\xdf\xa3"))
        or (ext == ".wav" and head.startswith(b"RIFF") and b"WAVE" in head[:12])
        or (ext == ".ogg" and head.startswith(b"OggS"))
        or (ext == ".flac" and head.startswith(b"fLaC"))
        or (ext == ".mp3" and (head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)))
        or (ext in (".m4a", ".mp4") and b"ftyp" in head[:12])
    )
    if not valid_sig:
        raise UnsafeFileError(
            f"Uploaded file content does not match a valid {ext.lstrip('.').upper()} audio header."
        )

    return {
        "sanitized_filename": sanitized,
        "extension": ext,
        "mime_type": CANONICAL_AUDIO_MIME_BY_EXT[ext],
        "file_size": len(raw_bytes),
    }


def _normalize_extracted_text(text: str) -> str:
    cleaned = _CONTROL_CHARS_RE.sub("", text or "")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_WHITESPACE_RUN_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    return _BLANK_LINES_RE.sub("\n\n", joined).strip()


def _safe_parse_xml(xml_bytes: bytes, *, part_name: str) -> ET.Element:
    if len(xml_bytes) > OOXML_MAX_XML_PART_BYTES:
        raise UnsafeFileError(f"XML part '{part_name}' exceeds maximum safe size.")
    if _XXE_DECL_RE.search(xml_bytes[:4096]) or _XXE_DECL_RE.search(xml_bytes):
        raise UnsafeFileError(
            f"Document XML part '{part_name}' contains forbidden DTD/ENTITY declarations."
        )
    try:
        return ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ExtractionError(f"Unable to parse malformed XML inside '{part_name}'.") from exc


def _decode_text_bytes(data: bytes) -> Tuple[str, str]:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ExtractionError("Unable to decode text file encoding safely.")


def _extract_txt(data: bytes, *, max_chars: int) -> ExtractionResult:
    decoded, encoding = _decode_text_bytes(data)
    text = _normalize_extracted_text(decoded)
    warnings: List[str] = []
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars].rstrip()
        truncated = True
        warnings.append(f"Extracted text exceeded {max_chars:,} characters and was truncated.")

    if not text:
        return ExtractionResult(
            status=ProcessingStatus.EXTRACTION_INSUFFICIENT.value,
            text="",
            text_length=0,
            page_count=1,
            warnings=["The text file contains no readable non-whitespace content."],
            metadata={"encoding": encoding, "truncated": False},
            error_code="empty_text",
            safe_error_message="No readable text content was found in the uploaded file.",
        )

    return ExtractionResult(
        status=ProcessingStatus.COMPLETED.value,
        text=text,
        text_length=len(text),
        page_count=1,
        pages=[ExtractedPage(page_number=1, text=text, section_title="Text Document")],
        warnings=warnings,
        metadata={"encoding": encoding, "truncated": truncated, "extractor": "stdlib_txt"},
    )


def _extract_csv(data: bytes, *, max_chars: int) -> ExtractionResult:
    decoded, encoding = _decode_text_bytes(data)
    reader = csv.reader(io.StringIO(decoded))
    rows: List[List[str]] = []
    max_rows = 5000
    warnings: List[str] = []
    for idx, row in enumerate(reader):
        if idx >= max_rows:
            warnings.append(f"CSV exceeded {max_rows:,} rows; remaining rows were skipped.")
            break
        cleaned_row = [cell.strip() for cell in row]
        if any(cleaned_row):
            rows.append(cleaned_row)

    if not rows:
        return ExtractionResult(
            status=ProcessingStatus.EXTRACTION_INSUFFICIENT.value,
            text="",
            text_length=0,
            page_count=1,
            warnings=["CSV contains no non-empty rows."],
            metadata={"encoding": encoding, "row_count": 0, "column_count": 0},
            error_code="empty_csv",
            safe_error_message="No readable rows were found in the uploaded CSV file.",
        )

    headers = rows[0]
    lines: List[str] = [f"Headers: {' | '.join(headers)}"]
    for row_idx, row in enumerate(rows[1:], start=1):
        pairs = []
        for col_idx, val in enumerate(row):
            if not val:
                continue
            col_name = headers[col_idx] if col_idx < len(headers) and headers[col_idx] else f"Column {col_idx + 1}"
            pairs.append(f"{col_name}: {val}")
        if pairs:
            lines.append(f"Row {row_idx}: " + "; ".join(pairs))

    text = _normalize_extracted_text("\n".join(lines))
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars].rstrip()
        truncated = True
        warnings.append(f"Extracted CSV text exceeded {max_chars:,} characters and was truncated.")

    return ExtractionResult(
        status=ProcessingStatus.COMPLETED.value,
        text=text,
        text_length=len(text),
        page_count=1,
        pages=[ExtractedPage(page_number=1, text=text, section_title="CSV Table")],
        warnings=warnings,
        metadata={
            "encoding": encoding,
            "row_count": len(rows),
            "column_count": max((len(r) for r in rows), default=0),
            "truncated": truncated,
            "extractor": "stdlib_csv",
        },
    )


def _extract_docx(data: bytes, *, max_chars: int) -> ExtractionResult:
    ns_w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs: List[str] = []
    warnings: List[str] = []

    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        doc_xml = zf.read("word/document.xml")
        root = _safe_parse_xml(doc_xml, part_name="word/document.xml")
        body = root.find(f"{ns_w}body")
        target = body if body is not None else root

        for child in target:
            if child.tag == f"{ns_w}p":
                texts = [t.text for t in child.iter(f"{ns_w}t") if t.text]
                line = "".join(texts).strip()
                if line:
                    paragraphs.append(line)
            elif child.tag == f"{ns_w}tbl":
                for tr in child.findall(f"{ns_w}tr"):
                    cells = []
                    for tc in tr.findall(f"{ns_w}tc"):
                        cell_txt = " ".join(
                            "".join(t.text for t in p.iter(f"{ns_w}t") if t.text).strip()
                            for p in tc.findall(f"{ns_w}p")
                        ).strip()
                        if cell_txt:
                            cells.append(cell_txt)
                    if cells:
                        paragraphs.append(" | ".join(cells))

        # Check optional headers/footers for contact info commonly placed there in resumes
        extra_parts = sorted(
            name
            for name in zf.namelist()
            if re.match(r"^word/(?:header|footer)\d+\.xml$", name)
        )
        header_lines: List[str] = []
        for part_name in extra_parts[:6]:
            part_root = _safe_parse_xml(zf.read(part_name), part_name=part_name)
            txt = " ".join(t.text.strip() for t in part_root.iter(f"{ns_w}t") if t.text and t.text.strip())
            if txt:
                header_lines.append(txt)
        if header_lines:
            paragraphs = header_lines + paragraphs

    text = _normalize_extracted_text("\n".join(paragraphs))
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars].rstrip()
        truncated = True
        warnings.append(f"Extracted DOCX text exceeded {max_chars:,} characters and was truncated.")

    if not text:
        return ExtractionResult(
            status=ProcessingStatus.EXTRACTION_INSUFFICIENT.value,
            text="",
            text_length=0,
            page_count=1,
            warnings=["DOCX contains no readable text paragraphs or table cells."],
            metadata={"extractor": "stdlib_docx", "truncated": False},
            error_code="empty_docx",
            safe_error_message="No readable text was found inside the uploaded DOCX file.",
        )

    approx_pages = max(1, (len(text) + 2999) // 3000)
    return ExtractionResult(
        status=ProcessingStatus.COMPLETED.value,
        text=text,
        text_length=len(text),
        page_count=approx_pages,
        pages=[ExtractedPage(page_number=1, text=text, section_title="Word Document")],
        warnings=warnings,
        metadata={
            "paragraph_count": len(paragraphs),
            "truncated": truncated,
            "extractor": "stdlib_docx",
            "page_count_estimated": True,
        },
    )


def _extract_xlsx(data: bytes, *, max_chars: int) -> ExtractionResult:
    ns_main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    warnings: List[str] = []
    pages: List[ExtractedPage] = []
    sheet_names: List[str] = []

    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        names_set = set(zf.namelist())
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in names_set:
            ss_root = _safe_parse_xml(zf.read("xl/sharedStrings.xml"), part_name="xl/sharedStrings.xml")
            for si in ss_root.findall(f"{ns_main}si"):
                txt = "".join(t.text for t in si.iter(f"{ns_main}t") if t.text)
                shared_strings.append(txt.strip())

        wb_root = _safe_parse_xml(zf.read("xl/workbook.xml"), part_name="xl/workbook.xml")
        for sheet_el in wb_root.iter(f"{ns_main}sheet"):
            sheet_names.append(sheet_el.attrib.get("name") or f"Sheet {len(sheet_names) + 1}")

        sheet_files = sorted(
            name
            for name in names_set
            if re.match(r"^xl/worksheets/sheet\d+\.xml$", name)
        )
        max_sheets = 20
        if len(sheet_files) > max_sheets:
            warnings.append(f"Workbook has {len(sheet_files)} sheets; only the first {max_sheets} were parsed.")
            sheet_files = sheet_files[:max_sheets]

        total_rows = 0
        for idx, sheet_path in enumerate(sheet_files):
            title = sheet_names[idx] if idx < len(sheet_names) else f"Sheet {idx + 1}"
            s_root = _safe_parse_xml(zf.read(sheet_path), part_name=sheet_path)
            sheet_lines: List[str] = [f"## Sheet: {title}"]
            for row_el in s_root.iter(f"{ns_main}row"):
                row_vals: List[str] = []
                for c_el in row_el.findall(f"{ns_main}c"):
                    cell_type = c_el.attrib.get("t", "")
                    val = ""
                    if cell_type == "s":
                        v_el = c_el.find(f"{ns_main}v")
                        if v_el is not None and v_el.text and v_el.text.isdigit():
                            s_idx = int(v_el.text)
                            if 0 <= s_idx < len(shared_strings):
                                val = shared_strings[s_idx]
                    elif cell_type == "inlineStr":
                        val = "".join(t.text for t in c_el.iter(f"{ns_main}t") if t.text).strip()
                    else:
                        v_el = c_el.find(f"{ns_main}v")
                        if v_el is not None and v_el.text:
                            val = v_el.text.strip()
                    if val:
                        row_vals.append(val)
                if row_vals:
                    total_rows += 1
                    sheet_lines.append(" | ".join(row_vals))
            if len(sheet_lines) > 1:
                pages.append(
                    ExtractedPage(
                        page_number=idx + 1,
                        text=_normalize_extracted_text("\n".join(sheet_lines)),
                        section_title=title,
                    )
                )

    combined = _normalize_extracted_text("\n\n".join(p.text for p in pages))
    truncated = False
    if len(combined) > max_chars:
        combined = combined[:max_chars].rstrip()
        truncated = True
        warnings.append(f"Extracted XLSX text exceeded {max_chars:,} characters and was truncated.")

    if not combined:
        return ExtractionResult(
            status=ProcessingStatus.EXTRACTION_INSUFFICIENT.value,
            text="",
            text_length=0,
            page_count=max(1, len(sheet_files)),
            warnings=["Spreadsheet contains no readable cell values."],
            metadata={"sheet_count": len(sheet_files), "extractor": "stdlib_xlsx"},
            error_code="empty_xlsx",
            safe_error_message="No readable cell values were found inside the uploaded XLSX file.",
        )

    return ExtractionResult(
        status=ProcessingStatus.COMPLETED.value,
        text=combined,
        text_length=len(combined),
        page_count=max(1, len(pages)),
        pages=pages,
        warnings=warnings,
        metadata={
            "sheet_count": len(sheet_files),
            "sheet_names": sheet_names[:20],
            "truncated": truncated,
            "extractor": "stdlib_xlsx",
        },
    )


def _unescape_pdf_literal(raw: bytes) -> str:
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == 0x5C and i + 1 < n:  # backslash
            nxt = raw[i + 1]
            mapping = {
                ord("n"): 0x0A,
                ord("r"): 0x0D,
                ord("t"): 0x09,
                ord("b"): 0x08,
                ord("f"): 0x0C,
                ord("("): ord("("),
                ord(")"): ord(")"),
                ord("\\"): ord("\\"),
            }
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
            elif ord("0") <= nxt <= ord("7"):
                oct_digits = raw[i + 1 : i + 4]
                m = re.match(rb"[0-7]{1,3}", oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    i += 1 + len(m.group(0))
                else:
                    i += 2
            elif nxt in (0x0A, 0x0D):
                i += 2
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(ch)
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("latin-1", errors="ignore")


def _extract_pdf_text_operators(stream_bytes: bytes) -> str:
    """Extract literal and hex text inside PDF BT...ET blocks (Tj, TJ, ')."""
    chunks: List[str] = []
    # Match balanced parentheses strings followed by Tj or ' or inside [...] TJ
    for block_match in re.finditer(rb"BT\b(.*?)ET\b", stream_bytes, re.DOTALL):
        block = block_match.group(1)
        pos = 0
        blen = len(block)
        while pos < blen:
            b = block[pos]
            if b == ord("("):
                depth = 1
                start = pos + 1
                pos += 1
                while pos < blen and depth > 0:
                    if block[pos] == ord("\\"):
                        pos += 2
                        continue
                    if block[pos] == ord("("):
                        depth += 1
                    elif block[pos] == ord(")"):
                        depth -= 1
                    pos += 1
                literal = block[start : pos - 1]
                decoded = _unescape_pdf_literal(literal)
                if decoded:
                    chunks.append(decoded)
            elif b == ord("<") and pos + 1 < blen and block[pos + 1] != ord("<"):
                end = block.find(b">", pos + 1)
                if end != -1:
                    hex_str = re.sub(rb"\s+", b"", block[pos + 1 : end])
                    if len(hex_str) % 2 == 1:
                        hex_str += b"0"
                    try:
                        raw_hex = bytes.fromhex(hex_str.decode("ascii"))
                        if raw_hex.startswith(b"\xfe\xff"):
                            chunks.append(raw_hex[2:].decode("utf-16-be", errors="ignore"))
                        else:
                            chunks.append(raw_hex.decode("latin-1", errors="ignore"))
                    except (ValueError, UnicodeDecodeError):
                        pass
                    pos = end + 1
                else:
                    pos += 1
            elif block[pos : pos + 2] in (b"T*", b"Td", b"TD"):
                if chunks and not chunks[-1].endswith("\n"):
                    chunks.append("\n")
                pos += 2
            else:
                pos += 1
        if chunks and not chunks[-1].endswith("\n"):
            chunks.append("\n")
    return "".join(chunks)


def _extract_pdf_stdlib(data: bytes, *, max_pages: int) -> Tuple[int, bool, List[ExtractedPage], List[str]]:
    """Dependency-free PDF text stream extractor with encryption and scanned-PDF detection."""
    warnings: List[str] = []
    # Check trailer/catalog encryption dictionary
    is_encrypted = bool(re.search(rb"/Encrypt\s+(?:\d+\s+\d+\s+R|<<)", data))
    if is_encrypted:
        return 0, True, [], warnings

    # Count /Type /Page objects (excluding /Type /Pages)
    page_matches = re.findall(rb"/Type\s*/Page(?![sA-Za-z])", data)
    page_count = max(1, len(page_matches)) if page_matches else 1
    if page_count > max_pages:
        raise FileValidationError(
            f"PDF has {page_count} pages, exceeding the maximum allowed limit of {max_pages} pages.",
            details={"page_count": page_count, "max_pages": max_pages},
        )

    stream_texts: List[str] = []
    for match in re.finditer(rb"<<(.*?)>>\s*stream\r?\n(.*?)\r?\n?endstream", data, re.DOTALL):
        dict_bytes = match.group(1)
        body = match.group(2)
        if b"/Subtype /Image" in dict_bytes or b"/Subtype/Image" in dict_bytes:
            continue
        decoded_stream = body
        if b"/FlateDecode" in dict_bytes:
            try:
                decoded_stream = zlib.decompress(body, bufsize=65536)
                if len(decoded_stream) > 10 * 1024 * 1024:
                    continue
            except zlib.error:
                continue
        txt = _normalize_extracted_text(_extract_pdf_text_operators(decoded_stream))
        if txt:
            stream_texts.append(txt)

    pages: List[ExtractedPage] = []
    if stream_texts:
        # Pair stream extracts up to page_count cleanly
        if len(stream_texts) <= page_count:
            for idx, txt in enumerate(stream_texts, start=1):
                pages.append(ExtractedPage(page_number=idx, text=txt, section_title=f"Page {idx}"))
        else:
            combined_all = "\n\n".join(stream_texts)
            pages.append(ExtractedPage(page_number=1, text=combined_all, section_title="Page 1"))

    return page_count, False, pages, warnings


def _extract_pdf(
    data: bytes,
    *,
    max_pages: int,
    max_chars: int,
    ocr_min_chars_per_page: int,
) -> ExtractionResult:
    extractor_name = "stdlib_pdf"
    warnings: List[str] = []
    pages: List[ExtractedPage] = []

    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            return ExtractionResult(
                status=ProcessingStatus.PASSWORD_PROTECTED.value,
                text="",
                text_length=0,
                page_count=0,
                error_code="password_protected_pdf",
                safe_error_message="This PDF is password-protected or encrypted. Remove the password and upload again.",
                metadata={"extractor": "pypdf"},
            )
        page_count = len(reader.pages)
        if page_count > max_pages:
            raise FileValidationError(
                f"PDF has {page_count} pages, exceeding the maximum allowed limit of {max_pages} pages.",
                details={"page_count": page_count, "max_pages": max_pages},
            )
        extractor_name = "pypdf"
        for idx, page in enumerate(reader.pages, start=1):
            raw_txt = page.extract_text() or ""
            norm_txt = _normalize_extracted_text(raw_txt)
            if norm_txt:
                pages.append(ExtractedPage(page_number=idx, text=norm_txt, section_title=f"Page {idx}"))
    except ImportError:
        page_count, is_encrypted, pages, warnings = _extract_pdf_stdlib(data, max_pages=max_pages)
        if is_encrypted:
            return ExtractionResult(
                status=ProcessingStatus.PASSWORD_PROTECTED.value,
                text="",
                text_length=0,
                page_count=0,
                error_code="password_protected_pdf",
                safe_error_message="This PDF is password-protected or encrypted. Remove the password and upload again.",
                metadata={"extractor": "stdlib_pdf"},
            )
    except FileValidationError:
        raise
    except Exception as exc:
        raise ExtractionError("The uploaded PDF appears corrupted or unreadable.") from exc

    combined = _normalize_extracted_text("\n\n".join(p.text for p in pages))
    alnum_count = sum(1 for ch in combined if ch.isalnum())
    min_expected = max(15, min(ocr_min_chars_per_page * max(1, page_count), 120))
    has_images = bool(re.search(rb"/Subtype\s*/Image", data))

    if alnum_count < min_expected:
        return ExtractionResult(
            status=ProcessingStatus.OCR_REQUIRED.value,
            text=combined,
            text_length=len(combined),
            page_count=page_count,
            pages=pages,
            warnings=[OCR_LIMITATION_MESSAGE],
            metadata={
                "extractor": extractor_name,
                "ocr_required": True,
                "ocr_supported": False,
                "has_embedded_images": has_images,
                "alnum_chars_extracted": alnum_count,
            },
            error_code="ocr_required",
            safe_error_message=OCR_LIMITATION_MESSAGE,
        )

    truncated = False
    if len(combined) > max_chars:
        combined = combined[:max_chars].rstrip()
        truncated = True
        warnings.append(f"Extracted PDF text exceeded {max_chars:,} characters and was truncated.")

    return ExtractionResult(
        status=ProcessingStatus.COMPLETED.value,
        text=combined,
        text_length=len(combined),
        page_count=page_count,
        pages=pages,
        warnings=warnings,
        metadata={
            "extractor": extractor_name,
            "ocr_required": False,
            "has_embedded_images": has_images,
            "truncated": truncated,
        },
    )


def extract_document_text(
    *,
    data: bytes,
    extension: str,
    max_pages: int = 100,
    max_chars: int = 250000,
    ocr_min_chars_per_page: int = 25,
) -> ExtractionResult:
    """Dispatch text extraction by validated extension without fabricating missing text."""
    ext = extension.lower().strip()
    if ext == ".txt":
        return _extract_txt(data, max_chars=max_chars)
    if ext == ".csv":
        return _extract_csv(data, max_chars=max_chars)
    if ext == ".docx":
        return _extract_docx(data, max_chars=max_chars)
    if ext == ".xlsx":
        return _extract_xlsx(data, max_chars=max_chars)
    if ext == ".pdf":
        return _extract_pdf(
            data,
            max_pages=max_pages,
            max_chars=max_chars,
            ocr_min_chars_per_page=ocr_min_chars_per_page,
        )
    raise FileValidationError(f"Unsupported file format '{ext}'.")
