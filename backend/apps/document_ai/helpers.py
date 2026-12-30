"""Pure-Python security helpers, normalizers, cache keys, and exporters for Phase 17."""

import hashlib
import html
import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from apps.document_ai.constants import (
    ATS_ESTIMATE_DISCLAIMER,
    DOCUMENT_COMPARISON_DISCLAIMER,
)

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_XML_BOUNDARY_RE = re.compile(
    r"</?\s*(?:document_content|document_a|document_b|resume_content|job_description|"
    r"voice_transcript|user_question|user_instructions|recipient_context|custom_fields|"
    r"system_instruction|context)\s*>",
    re.IGNORECASE,
)


def neutralize_prompt_boundaries(text: Optional[str], *, max_chars: Optional[int] = None) -> str:
    """Strip control bytes and neutralize XML wrapper tags inside untrusted document/voice text."""
    if not text:
        return ""
    cleaned = _CONTROL_RE.sub("", str(text)).replace("\r\n", "\n").strip()
    cleaned = _XML_BOUNDARY_RE.sub(lambda m: m.group(0).replace("<", "[").replace(">", "]"), cleaned)
    if max_chars is not None and len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rstrip()
    return cleaned


def build_cache_key(*parts: Any) -> str:
    """Return a deterministic SHA-256 cache fingerprint for identical AI requests."""
    serialized = json.dumps(parts, sort_keys=True, default=str, ensure_ascii=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def sanitize_safe_url(raw_url: Optional[str]) -> Optional[str]:
    """Allow strictly http/https/mailto URLs; reject javascript:, data:, vbscript:, etc."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    candidate = raw_url.strip()
    if not candidate:
        return None
    if re.match(r"^(?:www\.|linkedin\.com/|github\.com/)", candidate, re.IGNORECASE):
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
        return candidate[:500]
    if parsed.scheme.lower() == "mailto" and parsed.path and "@" in parsed.path:
        return candidate[:320]
    return None


def _clean_str(value: Any, *, max_len: int = 1000) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    text = _CONTROL_RE.sub("", value).strip()
    return text[:max_len]


def _clean_nullable_str(value: Any, *, max_len: int = 500) -> Optional[str]:
    cleaned = _clean_str(value, max_len=max_len)
    return cleaned if cleaned else None


def _clean_str_list(value: Any, *, max_items: int = 50, max_len: int = 400) -> List[str]:
    if not isinstance(value, list):
        return []
    out: List[str] = []
    seen = set()
    for item in value:
        s = _clean_str(item, max_len=max_len)
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
        if len(out) >= max_items:
            break
    return out


def clamp_score(value: Any, *, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = round(float(value))
    except (TypeError, ValueError):
        return default
    return max(0, min(100, int(num)))


def plain_text_to_safe_html(text: str) -> str:
    """Convert plain-text paragraphs into escaped safe HTML paragraphs for TipTap handoff."""
    cleaned = _CONTROL_RE.sub("", text or "").replace("\r\n", "\n").strip()
    if not cleaned:
        return "<p></p>"
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    html_parts = []
    for para in paragraphs:
        escaped = html.escape(para).replace("\n", "<br />")
        html_parts.append(f"<p>{escaped}</p>")
    return "".join(html_parts)


def strip_html_tags(text: str) -> str:
    return _HTML_TAG_RE.sub("", text or "").strip()


def normalize_resume_structured_data(raw: Any) -> Dict[str, Any]:
    """Normalize structured resume extraction strictly separating facts and uncertain fields."""
    data = raw if isinstance(raw, dict) else {}
    personal = data.get("personal_info") if isinstance(data.get("personal_info"), dict) else {}
    contact = data.get("contact_info") if isinstance(data.get("contact_info"), dict) else {}
    skills_raw = data.get("skills") if isinstance(data.get("skills"), dict) else {}

    education_out = []
    for item in (data.get("education") or [])[:20]:
        if not isinstance(item, dict):
            continue
        education_out.append(
            {
                "institution": _clean_str(item.get("institution"), max_len=200),
                "degree": _clean_str(item.get("degree"), max_len=200),
                "field_of_study": _clean_str(item.get("field_of_study"), max_len=200),
                "start_date": _clean_nullable_str(item.get("start_date"), max_len=60),
                "end_date": _clean_nullable_str(item.get("end_date"), max_len=60),
                "grade": _clean_nullable_str(item.get("grade"), max_len=60),
                "location": _clean_nullable_str(item.get("location"), max_len=120),
                "highlights": _clean_str_list(item.get("highlights"), max_items=10, max_len=300),
            }
        )

    experience_out = []
    for item in (data.get("experience") or [])[:25]:
        if not isinstance(item, dict):
            continue
        experience_out.append(
            {
                "company": _clean_str(item.get("company"), max_len=200),
                "role": _clean_str(item.get("role"), max_len=200),
                "location": _clean_nullable_str(item.get("location"), max_len=120),
                "start_date": _clean_nullable_str(item.get("start_date"), max_len=60),
                "end_date": _clean_nullable_str(item.get("end_date"), max_len=60),
                "is_current": bool(item.get("is_current", False)),
                "bullets": _clean_str_list(item.get("bullets"), max_items=15, max_len=500),
            }
        )

    projects_out = []
    for item in (data.get("projects") or [])[:20]:
        if not isinstance(item, dict):
            continue
        projects_out.append(
            {
                "name": _clean_str(item.get("name"), max_len=200),
                "role": _clean_nullable_str(item.get("role"), max_len=120),
                "technologies": _clean_str_list(item.get("technologies"), max_items=25, max_len=80),
                "start_date": _clean_nullable_str(item.get("start_date"), max_len=60),
                "end_date": _clean_nullable_str(item.get("end_date"), max_len=60),
                "url": sanitize_safe_url(item.get("url")),
                "description": _clean_str(item.get("description"), max_len=800),
                "highlights": _clean_str_list(item.get("highlights"), max_items=10, max_len=400),
            }
        )

    certifications_out = []
    for item in (data.get("certifications") or [])[:20]:
        if isinstance(item, str):
            certifications_out.append({"name": _clean_str(item, max_len=200), "issuer": None, "date": None, "credential_id": None})
        elif isinstance(item, dict):
            certifications_out.append(
                {
                    "name": _clean_str(item.get("name"), max_len=200),
                    "issuer": _clean_nullable_str(item.get("issuer"), max_len=160),
                    "date": _clean_nullable_str(item.get("date"), max_len=60),
                    "credential_id": _clean_nullable_str(item.get("credential_id"), max_len=120),
                }
            )

    uncertain_out = []
    for item in (data.get("uncertain_fields") or [])[:25]:
        if isinstance(item, str):
            uncertain_out.append({"field": _clean_str(item, max_len=100), "reason": "Flagged as uncertain or incomplete."})
        elif isinstance(item, dict):
            uncertain_out.append(
                {
                    "field": _clean_str(item.get("field"), max_len=100),
                    "reason": _clean_str(item.get("reason"), max_len=300),
                }
            )

    other_links = []
    for link in (contact.get("other_links") or [])[:10]:
        safe_link = sanitize_safe_url(link)
        if safe_link:
            other_links.append(safe_link)

    return {
        "data_origin": "extracted_facts",
        "personal_info": {
            "full_name": _clean_nullable_str(personal.get("full_name"), max_len=160),
            "headline": _clean_nullable_str(personal.get("headline"), max_len=240),
            "location": _clean_nullable_str(personal.get("location"), max_len=160),
        },
        "contact_info": {
            "email": _clean_nullable_str(contact.get("email"), max_len=200),
            "phone": _clean_nullable_str(contact.get("phone"), max_len=60),
            "linkedin": sanitize_safe_url(contact.get("linkedin")),
            "github": sanitize_safe_url(contact.get("github")),
            "portfolio": sanitize_safe_url(contact.get("portfolio")),
            "other_links": other_links,
        },
        "summary": _clean_nullable_str(data.get("summary"), max_len=2000),
        "education": education_out,
        "experience": experience_out,
        "skills": {
            "technical": _clean_str_list(skills_raw.get("technical"), max_items=60, max_len=80),
            "tools": _clean_str_list(skills_raw.get("tools"), max_items=50, max_len=80),
            "languages": _clean_str_list(skills_raw.get("languages"), max_items=40, max_len=80),
            "soft": _clean_str_list(skills_raw.get("soft"), max_items=30, max_len=80),
            "other": _clean_str_list(skills_raw.get("other"), max_items=40, max_len=80),
        },
        "projects": projects_out,
        "certifications": certifications_out,
        "achievements": _clean_str_list(data.get("achievements"), max_items=25, max_len=400),
        "publications": _clean_str_list(data.get("publications"), max_items=20, max_len=400),
        "internships": _clean_str_list(data.get("internships"), max_items=15, max_len=400),
        "spoken_languages": _clean_str_list(data.get("spoken_languages"), max_items=20, max_len=80),
        "extracurriculars": _clean_str_list(data.get("extracurriculars"), max_items=20, max_len=300),
        "uncertain_fields": uncertain_out,
        "extraction_notes": _clean_str_list(data.get("extraction_notes"), max_items=15, max_len=300),
    }


def normalize_resume_analysis(raw: Any) -> Dict[str, Any]:
    """Normalize resume quality + ATS-estimate payload with mandatory honest disclaimer."""
    data = raw if isinstance(raw, dict) else {}
    breakdown_raw = data.get("score_breakdown") if isinstance(data.get("score_breakdown"), dict) else {}
    breakdown_keys = (
        "completeness",
        "summary_strength",
        "skills_clarity",
        "experience_impact",
        "project_detail",
        "clarity_readability",
        "grammar_mechanics",
        "ats_formatting_readiness",
    )
    score_breakdown = {key: clamp_score(breakdown_raw.get(key)) for key in breakdown_keys}

    weak_sections = []
    for item in (data.get("weak_sections") or [])[:20]:
        if isinstance(item, dict):
            sev = _clean_str(item.get("severity"), max_len=16).lower()
            if sev not in ("low", "medium", "high"):
                sev = "medium"
            weak_sections.append(
                {
                    "section": _clean_str(item.get("section"), max_len=120),
                    "issue": _clean_str(item.get("issue"), max_len=400),
                    "severity": sev,
                    "suggestion": _clean_str(item.get("suggestion"), max_len=400),
                }
            )

    grammar_issues = []
    for item in (data.get("grammar_and_clarity_issues") or [])[:25]:
        if isinstance(item, dict):
            grammar_issues.append(
                {
                    "excerpt": _clean_str(item.get("excerpt"), max_len=300),
                    "issue": _clean_str(item.get("issue"), max_len=300),
                    "suggestion": _clean_str(item.get("suggestion"), max_len=300),
                }
            )

    recommendations = []
    for item in (data.get("recommendations") or [])[:25]:
        if isinstance(item, str):
            recommendations.append(
                {"priority": "medium", "category": "general", "title": _clean_str(item, max_len=160), "detail": ""}
            )
        elif isinstance(item, dict):
            prio = _clean_str(item.get("priority"), max_len=16).lower()
            if prio not in ("high", "medium", "low"):
                prio = "medium"
            recommendations.append(
                {
                    "priority": prio,
                    "category": _clean_str(item.get("category"), max_len=80) or "general",
                    "title": _clean_str(item.get("title"), max_len=180),
                    "detail": _clean_str(item.get("detail"), max_len=600),
                }
            )

    return {
        "is_estimate": True,
        "score_label": "Application-generated estimate (not an employer ATS score)",
        "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
        "quality_score": clamp_score(data.get("quality_score")),
        "ats_estimated_score": clamp_score(data.get("ats_estimated_score")),
        "score_breakdown": score_breakdown,
        "strengths": _clean_str_list(data.get("strengths"), max_items=15, max_len=300),
        "missing_information": _clean_str_list(data.get("missing_information"), max_items=20, max_len=300),
        "weak_sections": weak_sections,
        "grammar_and_clarity_issues": grammar_issues,
        "repetition_findings": _clean_str_list(data.get("repetition_findings"), max_items=15, max_len=300),
        "ats_observations": _clean_str_list(data.get("ats_observations"), max_items=15, max_len=300),
        "extracted_skills": _clean_str_list(data.get("extracted_skills"), max_items=80, max_len=80),
        "recommendations": recommendations,
        "overall_assessment": _clean_str(data.get("overall_assessment"), max_len=1500),
    }


def normalize_job_match_result(raw: Any) -> Dict[str, Any]:
    """Normalize resume-to-JD match result enforcing transparent criteria & anti-fabrication disclaimer."""
    data = raw if isinstance(raw, dict) else {}
    crit_raw = data.get("criteria_breakdown") if isinstance(data.get("criteria_breakdown"), dict) else {}
    criteria_keys = (
        "required_skills_match",
        "preferred_skills_match",
        "experience_alignment",
        "education_alignment",
        "keyword_coverage",
    )
    criteria = {k: clamp_score(crit_raw.get(k)) for k in criteria_keys}

    recs = []
    for item in (data.get("honest_recommendations") or [])[:20]:
        if isinstance(item, dict):
            prio = _clean_str(item.get("priority"), max_len=16).lower()
            if prio not in ("high", "medium", "low"):
                prio = "medium"
            recs.append(
                {
                    "priority": prio,
                    "area": _clean_str(item.get("area"), max_len=100),
                    "suggestion": _clean_str(item.get("suggestion"), max_len=500),
                }
            )
        elif isinstance(item, str):
            recs.append({"priority": "medium", "area": "alignment", "suggestion": _clean_str(item, max_len=500)})

    return {
        "is_estimate": True,
        "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
        "truthfulness_note": "Add missing skills to your resume only if you genuinely possess experience with them.",
        "estimated_match_score": clamp_score(data.get("estimated_match_score")),
        "criteria_breakdown": criteria,
        "required_skills_found": _clean_str_list(data.get("required_skills_found"), max_items=50, max_len=100),
        "required_skills_missing": _clean_str_list(data.get("required_skills_missing"), max_items=50, max_len=100),
        "preferred_skills_found": _clean_str_list(data.get("preferred_skills_found"), max_items=40, max_len=100),
        "preferred_skills_missing": _clean_str_list(data.get("preferred_skills_missing"), max_items=40, max_len=100),
        "keyword_coverage_notes": _clean_str_list(data.get("keyword_coverage_notes"), max_items=20, max_len=300),
        "experience_alignment_summary": _clean_str(data.get("experience_alignment_summary"), max_len=1000),
        "education_alignment_summary": _clean_str(data.get("education_alignment_summary"), max_len=800),
        "relevant_projects": _clean_str_list(data.get("relevant_projects"), max_items=15, max_len=300),
        "gaps": _clean_str_list(data.get("gaps"), max_items=20, max_len=350),
        "honest_recommendations": recs,
        "summary": _clean_str(data.get("summary"), max_len=1200),
    }


def normalize_resume_improvements(raw: Any) -> Dict[str, Any]:
    """Normalize non-destructive AI resume improvement suggestions."""
    data = raw if isinstance(raw, dict) else {}
    bullets = []
    for item in (data.get("improved_bullets") or [])[:25]:
        if isinstance(item, dict):
            bullets.append(
                {
                    "section": _clean_str(item.get("section"), max_len=120),
                    "original": _clean_str(item.get("original"), max_len=500),
                    "suggested": _clean_str(item.get("suggested"), max_len=600),
                    "rationale": _clean_str(item.get("rationale"), max_len=350),
                }
            )
    projects = []
    for item in (data.get("project_improvements") or [])[:15]:
        if isinstance(item, dict):
            projects.append(
                {
                    "project": _clean_str(item.get("project"), max_len=160),
                    "original": _clean_str(item.get("original"), max_len=500),
                    "suggested": _clean_str(item.get("suggested"), max_len=600),
                    "rationale": _clean_str(item.get("rationale"), max_len=350),
                }
            )
    return {
        "data_origin": "ai_suggestions",
        "auto_applied": False,
        "improved_summary": _clean_str(data.get("improved_summary"), max_len=2000),
        "improved_bullets": bullets,
        "project_improvements": projects,
        "missing_skill_suggestions": _clean_str_list(data.get("missing_skill_suggestions"), max_items=30, max_len=140),
        "formatting_and_grammar_fixes": _clean_str_list(data.get("formatting_and_grammar_fixes"), max_items=25, max_len=350),
        "warnings": _clean_str_list(data.get("warnings"), max_items=15, max_len=300),
    }


def normalize_document_summary(raw: Any, *, style: str, coverage_note: str) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    sections = []
    for item in (data.get("sections") or [])[:30]:
        if isinstance(item, dict):
            sections.append(
                {
                    "title": _clean_str(item.get("title"), max_len=180),
                    "summary": _clean_str(item.get("summary"), max_len=1000),
                    "page_reference": _clean_nullable_str(item.get("page_reference"), max_len=40),
                }
            )
    return {
        "style": style,
        "summary": _clean_str(data.get("summary"), max_len=6000),
        "key_points": _clean_str_list(data.get("key_points"), max_items=30, max_len=400),
        "sections": sections,
        "highlights": _clean_str_list(data.get("highlights"), max_items=20, max_len=350),
        "limitations": _clean_str_list(data.get("limitations"), max_items=15, max_len=350),
        "coverage_note": coverage_note,
    }


def normalize_document_qa_answer(raw: Any, *, valid_chunk_indices: set) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    found = bool(data.get("found_in_document", False))
    citations = []
    for item in (data.get("citations") or [])[:12]:
        if not isinstance(item, dict):
            continue
        raw_idx = item.get("chunk_index")
        try:
            c_idx = int(raw_idx)
        except (TypeError, ValueError):
            continue
        if valid_chunk_indices and c_idx not in valid_chunk_indices:
            continue
        pnum = item.get("page_number")
        try:
            pnum_int = int(pnum) if pnum is not None and str(pnum).strip() != "" else None
        except (TypeError, ValueError):
            pnum_int = None
        citations.append(
            {
                "chunk_index": c_idx,
                "page_number": pnum_int,
                "section_title": _clean_str(item.get("section_title"), max_len=140),
                "quote": _clean_str(item.get("quote"), max_len=400),
            }
        )

    answer = _clean_str(data.get("answer"), max_len=4000)
    if not answer:
        found = False
        answer = "The requested information was not found in the supplied document."

    return {
        "answer": answer,
        "found_in_document": found,
        "confidence_note": _clean_str(data.get("confidence_note"), max_len=300),
        "citations": citations,
        "limitations": _clean_str_list(data.get("limitations"), max_items=10, max_len=300),
    }


def normalize_document_extraction(raw: Any, *, requested_custom_fields: List[str]) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    entities = []
    for item in (data.get("entities") or [])[:40]:
        if isinstance(item, dict):
            entities.append(
                {
                    "name": _clean_str(item.get("name"), max_len=200),
                    "type": _clean_str(item.get("type"), max_len=80),
                    "context": _clean_str(item.get("context"), max_len=300),
                }
            )
    action_items = []
    for item in (data.get("action_items") or [])[:30]:
        if isinstance(item, dict):
            action_items.append(
                {
                    "description": _clean_str(item.get("description"), max_len=400),
                    "owner": _clean_nullable_str(item.get("owner"), max_len=120),
                    "deadline": _clean_nullable_str(item.get("deadline"), max_len=100),
                }
            )
    clauses = []
    for item in (data.get("clauses") or [])[:25]:
        if isinstance(item, dict):
            clauses.append(
                {
                    "title": _clean_str(item.get("title"), max_len=200),
                    "summary": _clean_str(item.get("summary"), max_len=600),
                }
            )
    raw_custom = data.get("custom_fields") if isinstance(data.get("custom_fields"), dict) else {}
    custom_out: Dict[str, Any] = {}
    for field_name in requested_custom_fields[:20]:
        val = raw_custom.get(field_name)
        if isinstance(val, list):
            custom_out[field_name] = _clean_str_list(val, max_items=20, max_len=300)
        elif val is None or str(val).strip() == "":
            custom_out[field_name] = None
        else:
            custom_out[field_name] = _clean_str(val, max_len=600)

    return {
        "names": _clean_str_list(data.get("names"), max_items=50, max_len=160),
        "organizations": _clean_str_list(data.get("organizations"), max_items=50, max_len=200),
        "dates": _clean_str_list(data.get("dates"), max_items=50, max_len=120),
        "amounts": _clean_str_list(data.get("amounts"), max_items=50, max_len=120),
        "addresses": _clean_str_list(data.get("addresses"), max_items=30, max_len=300),
        "contacts": _clean_str_list(data.get("contacts"), max_items=40, max_len=200),
        "reference_numbers": _clean_str_list(data.get("reference_numbers"), max_items=40, max_len=140),
        "entities": entities,
        "action_items": action_items,
        "deadlines": _clean_str_list(data.get("deadlines"), max_items=30, max_len=240),
        "decisions": _clean_str_list(data.get("decisions"), max_items=30, max_len=350),
        "clauses": clauses,
        "custom_fields": custom_out,
        "extraction_notes": _clean_str_list(data.get("extraction_notes"), max_items=15, max_len=300),
    }


def normalize_document_comparison(raw: Any, *, diff_stats: Dict[str, Any]) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    diffs = []
    for item in (data.get("differences") or [])[:30]:
        if isinstance(item, dict):
            diffs.append(
                {
                    "topic": _clean_str(item.get("topic"), max_len=180),
                    "document_a": _clean_str(item.get("document_a"), max_len=500),
                    "document_b": _clean_str(item.get("document_b"), max_len=500),
                    "note": _clean_str(item.get("note"), max_len=350),
                }
            )
    changed_vals = []
    for item in (data.get("changed_values_or_dates") or [])[:30]:
        if isinstance(item, dict):
            changed_vals.append(
                {
                    "item": _clean_str(item.get("item"), max_len=180),
                    "value_in_a": _clean_str(item.get("value_in_a"), max_len=240),
                    "value_in_b": _clean_str(item.get("value_in_b"), max_len=240),
                }
            )
    return {
        "disclaimer": DOCUMENT_COMPARISON_DISCLAIMER,
        "is_legal_review": False,
        "summary": _clean_str(data.get("summary"), max_len=2500),
        "similarities": _clean_str_list(data.get("similarities"), max_items=25, max_len=400),
        "differences": diffs,
        "added_in_b": _clean_str_list(data.get("added_in_b"), max_items=25, max_len=400),
        "removed_from_a": _clean_str_list(data.get("removed_from_a"), max_items=25, max_len=400),
        "changed_values_or_dates": changed_vals,
        "inconsistencies": _clean_str_list(data.get("inconsistencies"), max_items=20, max_len=400),
        "limitations": _clean_str_list(data.get("limitations"), max_items=15, max_len=350),
        "deterministic_diff": diff_stats,
    }


def normalize_voice_email_draft(raw: Any, *, include_subject: bool, original_transcript: str) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    raw_body = strip_html_tags(_clean_str(data.get("body_text"), max_len=12000))
    # Strip accidental leading "Subject: ..." line if the model slipped one in
    body_lines = raw_body.splitlines()
    if body_lines and re.match(r"^subject\s*:", body_lines[0], re.IGNORECASE):
        body_lines = body_lines[1:]
        while body_lines and not body_lines[0].strip():
            body_lines = body_lines[1:]
    body_text = "\n".join(body_lines).strip()

    subject = ""
    if include_subject:
        subject = strip_html_tags(_clean_str(data.get("subject"), max_len=160))
        subject = re.sub(r"^subject\s*:\s*", "", subject, flags=re.IGNORECASE).strip()

    return {
        "subject": subject,
        "body_text": body_text,
        "body_html": plain_text_to_safe_html(body_text),
        "cleaned_transcript": _clean_str(data.get("cleaned_transcript"), max_len=10000) or original_transcript.strip(),
        "preserved_details": _clean_str_list(data.get("preserved_details"), max_items=25, max_len=240),
        "missing_information": _clean_str_list(data.get("missing_information"), max_items=15, max_len=240),
        "notes": _clean_str(data.get("notes"), max_len=800),
        "auto_sent": False,
        "requires_user_review": True,
    }


def render_resume_report_markdown(
    *,
    resume_title: str,
    original_filename: str,
    analysis_version: int,
    analysis_type: str,
    quality_score: Optional[int],
    ats_estimated_score: Optional[int],
    score_breakdown: Dict[str, Any],
    missing_information: List[str],
    weak_sections: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    match_details: Optional[Dict[str, Any]] = None,
    ats_disclaimer: str = ATS_ESTIMATE_DISCLAIMER,
) -> str:
    """Export a clean, truthful Markdown resume analysis report."""
    lines = [
        f"# Resume Analysis Report — {resume_title}",
        "",
        f"- **Source file:** {original_filename}",
        f"- **Analysis version:** v{analysis_version}",
        f"- **Analysis type:** {analysis_type}",
        "",
        f"> **Disclaimer:** {ats_disclaimer}",
        "",
    ]
    if quality_score is not None:
        lines.append(f"## Estimated Quality Score: {quality_score}/100")
    if ats_estimated_score is not None:
        lines.append(f"## Application-Estimated ATS Readiness: {ats_estimated_score}/100")
    if score_breakdown:
        lines.append("")
        lines.append("### Score Breakdown")
        for key, val in score_breakdown.items():
            lines.append(f"- **{key.replace('_', ' ').title()}:** {val}/100")

    if match_details:
        lines.append("")
        lines.append(f"## Job Description Match Estimate: {match_details.get('estimated_match_score', 0)}/100")
        found = match_details.get("required_skills_found") or []
        missing = match_details.get("required_skills_missing") or []
        if found:
            lines.append(f"- **Required skills found:** {', '.join(found)}")
        if missing:
            lines.append(f"- **Required skills missing:** {', '.join(missing)}")
        for gap in match_details.get("gaps") or []:
            lines.append(f"- Gap: {gap}")

    if missing_information:
        lines.append("")
        lines.append("## Missing Information")
        for item in missing_information:
            lines.append(f"- {item}")

    if weak_sections:
        lines.append("")
        lines.append("## Weak Sections")
        for item in weak_sections:
            lines.append(
                f"- **[{item.get('severity', 'medium').upper()}] {item.get('section', 'Section')}:** "
                f"{item.get('issue', '')} — *Suggestion:* {item.get('suggestion', '')}"
            )

    if recommendations:
        lines.append("")
        lines.append("## Recommendations")
        for rec in recommendations:
            lines.append(
                f"- **({rec.get('priority', 'medium').upper()}) {rec.get('title', '')}:** {rec.get('detail', '')}"
            )

    lines.append("")
    return "\n".join(lines)
