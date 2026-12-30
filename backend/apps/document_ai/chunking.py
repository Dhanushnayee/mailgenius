"""Pure-Python text chunking, grounded lexical retrieval, snippets, and deterministic diffs."""

from collections import Counter
from dataclasses import dataclass
import difflib
import math
import re
from typing import Any, Dict, List, Optional, Sequence

_TOKEN_RE = re.compile(r"[A-Za-z0-9\u0900-\u0D7F]{2,}")
_HEADING_RE = re.compile(r"^(?:#{1,4}\s+.+|[A-Z][A-Z0-9 /&\-]{2,50}:?)$")

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "are",
        "was",
        "were",
        "have",
        "has",
        "had",
        "not",
        "but",
        "what",
        "which",
        "who",
        "whom",
        "where",
        "when",
        "why",
        "how",
        "does",
        "did",
        "can",
        "could",
        "would",
        "should",
        "about",
        "into",
        "over",
        "under",
        "between",
        "there",
        "their",
        "they",
        "them",
        "your",
        "our",
        "his",
        "her",
        "its",
        "also",
        "than",
        "then",
        "been",
        "being",
        "will",
        "shall",
        "may",
        "might",
        "must",
        "document",
        "please",
        "tell",
        "give",
        "explain",
    }
)


@dataclass(frozen=True)
class TextChunkData:
    chunk_index: int
    content: str
    page_number: Optional[int]
    section_title: str
    char_start: int
    char_end: int
    token_estimate: int


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _detect_heading(paragraph: str) -> Optional[str]:
    first_line = (paragraph.split("\n", 1)[0] or "").strip()
    if 3 <= len(first_line) <= 72 and _HEADING_RE.match(first_line):
        return first_line.lstrip("#").strip().rstrip(":")
    return None


def chunk_document_pages(
    pages: Sequence[Any],
    *,
    fallback_text: str = "",
    chunk_size: int = 1500,
    chunk_overlap: int = 200,
) -> List[TextChunkData]:
    """Split extracted pages or text into overlapping paragraph-aware chunks."""
    chunk_size = max(250, int(chunk_size))
    chunk_overlap = max(0, min(int(chunk_overlap), chunk_size // 2))

    normalized_pages: List[Dict[str, Any]] = []
    if pages:
        for page in pages:
            if isinstance(page, dict):
                txt = (page.get("text") or "").strip()
                pnum = page.get("page_number")
                stitle = (page.get("section_title") or "").strip()
            else:
                txt = (getattr(page, "text", "") or "").strip()
                pnum = getattr(page, "page_number", None)
                stitle = (getattr(page, "section_title", "") or "").strip()
            if txt:
                normalized_pages.append({"page_number": pnum, "section_title": stitle, "text": txt})
    elif fallback_text.strip():
        normalized_pages.append({"page_number": 1, "section_title": "Document", "text": fallback_text.strip()})

    chunks: List[TextChunkData] = []
    global_offset = 0

    for page in normalized_pages:
        page_text = page["text"]
        page_number = page["page_number"]
        current_section = page["section_title"] or (f"Page {page_number}" if page_number else "Document")
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", page_text) if p.strip()]
        if not paragraphs:
            continue

        buffer = ""
        buffer_start = global_offset

        def _flush(buf: str, start_pos: int, sec: str) -> None:
            cleaned = buf.strip()
            if not cleaned:
                return
            chunks.append(
                TextChunkData(
                    chunk_index=len(chunks),
                    content=cleaned,
                    page_number=page_number,
                    section_title=sec[:120],
                    char_start=start_pos,
                    char_end=start_pos + len(cleaned),
                    token_estimate=estimate_tokens(cleaned),
                )
            )

        for para in paragraphs:
            maybe_heading = _detect_heading(para)
            if maybe_heading:
                current_section = maybe_heading

            # Split an individual giant paragraph safely
            if len(para) > chunk_size:
                if buffer:
                    _flush(buffer, buffer_start, current_section)
                    buffer = ""
                step = max(1, chunk_size - chunk_overlap)
                pos = 0
                while pos < len(para):
                    piece = para[pos : pos + chunk_size].strip()
                    if piece:
                        _flush(piece, global_offset + pos, current_section)
                    pos += step
                global_offset += len(para) + 2
                buffer_start = global_offset
                continue

            candidate = f"{buffer}\n\n{para}" if buffer else para
            if len(candidate) <= chunk_size:
                if not buffer:
                    buffer_start = global_offset
                buffer = candidate
            else:
                _flush(buffer, buffer_start, current_section)
                overlap_tail = buffer[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
                if overlap_tail and len(overlap_tail) + len(para) + 2 <= chunk_size:
                    buffer = f"{overlap_tail}\n\n{para}"
                    buffer_start = max(0, global_offset - len(overlap_tail))
                else:
                    buffer = para
                    buffer_start = global_offset
            global_offset += len(para) + 2

        if buffer:
            _flush(buffer, buffer_start, current_section)

    return chunks


def _tokenize(text: str) -> List[str]:
    return [
        tok.lower()
        for tok in _TOKEN_RE.findall(text or "")
        if tok.lower() not in _STOPWORDS
    ]


def retrieve_relevant_chunks(
    question: str,
    chunks: Sequence[Any],
    *,
    top_k: int = 6,
    max_total_chars: int = 10000,
) -> List[Dict[str, Any]]:
    """Rank chunks using BM25-inspired lexical overlap + exact phrase boost."""
    if not chunks:
        return []

    q_clean = (question or "").strip().lower()
    q_tokens = _tokenize(q_clean)
    if not q_tokens:
        # Fallback to raw non-empty short tokens
        q_tokens = [tok.lower() for tok in _TOKEN_RE.findall(q_clean)]

    docs: List[Dict[str, Any]] = []
    df: Counter = Counter()
    total_len = 0

    for item in chunks:
        if isinstance(item, dict):
            content = item.get("content", "")
            idx = item.get("chunk_index", 0)
            pnum = item.get("page_number")
            sec = item.get("section_title", "")
        else:
            content = getattr(item, "content", "")
            idx = getattr(item, "chunk_index", 0)
            pnum = getattr(item, "page_number", None)
            sec = getattr(item, "section_title", "")
        tokens = _tokenize(content)
        tf = Counter(tokens)
        total_len += max(1, len(tokens))
        for tok in tf:
            df[tok] += 1
        docs.append(
            {
                "chunk_index": int(idx),
                "page_number": pnum,
                "section_title": sec or "",
                "content": content,
                "tf": tf,
                "doc_len": max(1, len(tokens)),
            }
        )

    n_docs = len(docs)
    avgdl = total_len / max(1, n_docs)
    k1 = 1.5
    b = 0.75

    scored: List[Dict[str, Any]] = []
    q_bigrams = [f"{q_tokens[i]} {q_tokens[i + 1]}" for i in range(len(q_tokens) - 1)]

    for doc in docs:
        score = 0.0
        lower_content = doc["content"].lower()
        for tok in set(q_tokens):
            freq = doc["tf"].get(tok, 0)
            if freq == 0:
                continue
            idf = math.log((n_docs - df[tok] + 0.5) / (df[tok] + 0.5) + 1.0)
            denom = freq + k1 * (1.0 - b + b * (doc["doc_len"] / avgdl))
            score += idf * ((freq * (k1 + 1.0)) / denom)
        # Boost exact phrase / bigram hits
        for bg in q_bigrams:
            if bg in lower_content:
                score += 1.25
        if len(q_clean) >= 6 and q_clean in lower_content:
            score += 3.0
        scored.append(
            {
                "chunk_index": doc["chunk_index"],
                "page_number": doc["page_number"],
                "section_title": doc["section_title"],
                "content": doc["content"],
                "score": round(score, 4),
            }
        )

    scored.sort(key=lambda item: (-item["score"], item["chunk_index"]))

    selected: List[Dict[str, Any]] = []
    used_chars = 0
    for item in scored:
        if len(selected) >= top_k:
            break
        # Include at least top 2 chunks even if lexical score is 0 so model can honestly say not found
        if item["score"] == 0 and len(selected) >= min(2, top_k):
            break
        piece_len = len(item["content"])
        if selected and used_chars + piece_len > max_total_chars:
            continue
        selected.append(item)
        used_chars += piece_len

    # Re-order by natural reading order for cleaner model reasoning
    selected.sort(key=lambda item: item["chunk_index"])
    return selected


def sample_document_for_budget(
    chunks: Sequence[Any],
    *,
    fallback_text: str,
    max_chars: int = 12000,
) -> Dict[str, Any]:
    """Select full text when within budget, or evenly sampled chunks with honest coverage note."""
    if len(fallback_text or "") <= max_chars:
        return {
            "text": (fallback_text or "").strip(),
            "is_sampled": False,
            "total_chunks": len(chunks),
            "included_chunks": len(chunks),
            "coverage_note": "Full extracted document text is included.",
        }

    if not chunks:
        trimmed = (fallback_text or "")[:max_chars].rstrip()
        return {
            "text": trimmed,
            "is_sampled": True,
            "total_chunks": 1,
            "included_chunks": 1,
            "coverage_note": f"Document exceeded {max_chars:,} characters; analyzed the opening excerpt only.",
        }

    total = len(chunks)
    selected_indices: List[int] = []
    # Always prioritize first, last, and evenly spaced interior chunks
    max_possible = max(2, max_chars // 1200)
    if total <= max_possible:
        selected_indices = list(range(total))
    else:
        step = (total - 1) / max(1, max_possible - 1)
        selected_indices = sorted({round(i * step) for i in range(max_possible)})

    parts: List[str] = []
    used = 0
    included = 0
    for idx in selected_indices:
        ch = chunks[idx]
        content = ch.get("content", "") if isinstance(ch, dict) else getattr(ch, "content", "")
        pnum = ch.get("page_number") if isinstance(ch, dict) else getattr(ch, "page_number", None)
        sec = ch.get("section_title", "") if isinstance(ch, dict) else getattr(ch, "section_title", "")
        label = f"[Chunk {idx}" + (f" | Page {pnum}" if pnum else "") + (f" | {sec}" if sec else "") + "]"
        block = f"{label}\n{content}"
        if parts and used + len(block) + 2 > max_chars:
            break
        parts.append(block[: max_chars - used])
        used += len(parts[-1]) + 2
        included += 1

    return {
        "text": "\n\n".join(parts),
        "is_sampled": included < total,
        "total_chunks": total,
        "included_chunks": included,
        "coverage_note": (
            f"Representative sample included: {included} of {total} document chunks "
            f"(bounded to {max_chars:,} characters for model context safety)."
            if included < total
            else "Full extracted document text is included."
        ),
    }


def build_search_snippet(text: str, query: str, *, radius: int = 110) -> str:
    """Return a clean plain-text excerpt around the first matched term."""
    clean_text = (text or "").strip()
    if not clean_text:
        return ""
    q = (query or "").strip().lower()
    if not q:
        return clean_text[: radius * 2] + ("..." if len(clean_text) > radius * 2 else "")

    lower_text = clean_text.lower()
    idx = lower_text.find(q)
    if idx == -1:
        for tok in _tokenize(q):
            idx = lower_text.find(tok)
            if idx != -1:
                break
    if idx == -1:
        return clean_text[: radius * 2] + ("..." if len(clean_text) > radius * 2 else "")

    start = max(0, idx - radius)
    end = min(len(clean_text), idx + len(q) + radius)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(clean_text) else ""
    return f"{prefix}{clean_text[start:end].strip()}{suffix}"


def compute_deterministic_text_diff(text_a: str, text_b: str, *, max_items: int = 30) -> Dict[str, Any]:
    """Compute line-level deterministic diff statistics for resume/document comparison."""
    lines_a = [ln.strip() for ln in (text_a or "").splitlines() if ln.strip()]
    lines_b = [ln.strip() for ln in (text_b or "").splitlines() if ln.strip()]

    matcher = difflib.SequenceMatcher(None, lines_a, lines_b)
    similarity_ratio = round(matcher.ratio() * 100, 1)

    added: List[str] = []
    removed: List[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "delete"):
            for ln in lines_a[i1:i2]:
                if len(removed) < max_items:
                    removed.append(ln[:240])
        if tag in ("replace", "insert"):
            for ln in lines_b[j1:j2]:
                if len(added) < max_items:
                    added.append(ln[:240])

    return {
        "lexical_similarity_percent": similarity_ratio,
        "line_count_a": len(lines_a),
        "line_count_b": len(lines_b),
        "word_count_a": len((text_a or "").split()),
        "word_count_b": len((text_b or "").split()),
        "added_lines_sample": added,
        "removed_lines_sample": removed,
    }
