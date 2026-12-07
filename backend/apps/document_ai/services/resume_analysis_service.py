"""Resume AI analysis, ATS-estimate scoring, JD matching, improvement suggestions, comparison & export."""

import hashlib
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Max

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.services.ai_service import AIService
from apps.document_ai.chunking import compute_deterministic_text_diff
from apps.document_ai.constants import (
    ATS_ESTIMATE_DISCLAIMER,
    ProcessingStatus,
    RESUME_IMPROVE_FOCUS_AREAS,
    ResumeAnalysisType,
)
from apps.document_ai.exceptions import ExtractionError, FileValidationError, ResourceNotFoundError
from apps.document_ai.helpers import (
    build_cache_key,
    neutralize_prompt_boundaries,
    normalize_job_match_result,
    normalize_resume_analysis,
    normalize_resume_improvements,
    render_resume_report_markdown,
)
from apps.document_ai.models import ResumeAnalysis, ResumeDocument


class ResumeAnalysisService:
    """Non-destructive versioned Resume AI analysis reusing Phase 9 AIService exclusively."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def _get_ready_resume(self, *, user, resume_id) -> ResumeDocument:
        try:
            resume = ResumeDocument.objects.get(id=resume_id, user=user)
        except ResumeDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Resume document not found.") from exc
        if resume.processing_status != ProcessingStatus.COMPLETED.value or not resume.extracted_text.strip():
            raise ExtractionError(
                resume.safe_error_message
                or "Resume text extraction is incomplete; AI analysis cannot run on this file.",
                code=resume.error_code or "extraction_incomplete",
            )
        return resume

    def _next_analysis_version(self, resume: ResumeDocument) -> int:
        max_ver = (
            ResumeAnalysis.objects.filter(resume_document=resume).aggregate(m=Max("analysis_version"))["m"]
            or 0
        )
        return int(max_ver) + 1

    def _prompt_budget(self) -> int:
        return int(getattr(settings, "DOCUMENT_AI_PROMPT_CHAR_BUDGET", 14000))

    def analyze_resume(
        self,
        *,
        user,
        resume_id,
        target_role: str = "",
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Run quality + application-estimated ATS readiness analysis with cache reuse."""
        resume = self._get_ready_resume(user=user, resume_id=resume_id)
        clean_role = neutralize_prompt_boundaries(target_role, max_chars=160)
        cache_key = build_cache_key(
            "resume_analyze",
            "1.0.0",
            resume.file_checksum,
            clean_role.lower(),
        )
        if not force_refresh:
            cached = (
                ResumeAnalysis.objects.filter(
                    user=user,
                    resume_document=resume,
                    analysis_type=ResumeAnalysisType.QUALITY_ATS.value,
                    cache_key=cache_key,
                )
                .order_by("-created_at")
                .first()
            )
            if cached is not None:
                return {"analysis": cached, "cached": True}

        safe_resume = neutralize_prompt_boundaries(resume.extracted_text, max_chars=self._prompt_budget())
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="resume_analyze",
            variables={
                "resume_content": safe_resume,
                "target_role": clean_role or "Not specified",
            },
        )
        normalized = normalize_resume_analysis(ai_result.parsed_json)

        with transaction.atomic():
            # Lock parent resume row so concurrent analyses get monotonic version numbers
            ResumeDocument.objects.select_for_update().get(id=resume.id)
            next_ver = self._next_analysis_version(resume)
            analysis = ResumeAnalysis.objects.create(
                user=user,
                resume_document=resume,
                analysis_version=next_ver,
                analysis_type=ResumeAnalysisType.QUALITY_ATS.value,
                target_role=clean_role,
                structured_resume_data=resume.user_corrected_data or resume.structured_data or {},
                quality_score=normalized["quality_score"],
                ats_estimated_score=normalized["ats_estimated_score"],
                score_breakdown=normalized["score_breakdown"],
                extracted_skills=normalized["extracted_skills"],
                strengths=normalized["strengths"],
                missing_information=normalized["missing_information"],
                weak_sections=normalized["weak_sections"],
                recommendations=normalized["recommendations"],
                improved_content={
                    "grammar_and_clarity_issues": normalized["grammar_and_clarity_issues"],
                    "repetition_findings": normalized["repetition_findings"],
                    "ats_observations": normalized["ats_observations"],
                },
                overall_assessment=normalized["overall_assessment"],
                ats_disclaimer=ATS_ESTIMATE_DISCLAIMER,
                cache_key=cache_key,
                prompt_version="1.0.0",
                model_used=ai_result.model,
                ai_request_id=ai_result.metadata.get("request_id", ""),
            )
            meta = request_meta or {}
            record_audit_event(
                user=user,
                action=AuditAction.RESUME_ANALYZED.value,
                ip_address=meta.get("ip_address"),
                user_agent=meta.get("user_agent", ""),
                metadata={
                    "resume_id": str(resume.id),
                    "analysis_id": str(analysis.id),
                    "analysis_version": analysis.analysis_version,
                    "model_used": ai_result.model,
                },
            )

        return {"analysis": analysis, "cached": False}

    def match_job_description(
        self,
        *,
        user,
        resume_id,
        job_description: str,
        job_title: str = "",
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Compare a resume honestly against a supplied job description."""
        resume = self._get_ready_resume(user=user, resume_id=resume_id)
        clean_jd = neutralize_prompt_boundaries(job_description, max_chars=7000)
        if len(clean_jd) < 30:
            raise FileValidationError("Job description must be at least 30 characters long.")
        clean_title = neutralize_prompt_boundaries(job_title, max_chars=200)
        jd_hash = hashlib.sha256(clean_jd.encode("utf-8")).hexdigest()

        cache_key = build_cache_key(
            "resume_match_job",
            "1.0.0",
            resume.file_checksum,
            jd_hash,
            clean_title.lower(),
        )
        if not force_refresh:
            cached = (
                ResumeAnalysis.objects.filter(
                    user=user,
                    resume_document=resume,
                    analysis_type=ResumeAnalysisType.JOB_MATCH.value,
                    cache_key=cache_key,
                )
                .order_by("-created_at")
                .first()
            )
            if cached is not None:
                return {"analysis": cached, "cached": True}

        resume_budget = max(4000, self._prompt_budget() - len(clean_jd))
        safe_resume = neutralize_prompt_boundaries(resume.extracted_text, max_chars=resume_budget)
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="resume_match_job",
            variables={
                "resume_content": safe_resume,
                "job_description": clean_jd,
                "job_title": clean_title or "Not specified",
            },
        )
        normalized = normalize_job_match_result(ai_result.parsed_json)

        with transaction.atomic():
            ResumeDocument.objects.select_for_update().get(id=resume.id)
            next_ver = self._next_analysis_version(resume)
            analysis = ResumeAnalysis.objects.create(
                user=user,
                resume_document=resume,
                analysis_version=next_ver,
                analysis_type=ResumeAnalysisType.JOB_MATCH.value,
                target_role=clean_title[:160],
                job_title=clean_title,
                job_description_hash=jd_hash,
                job_description_excerpt=clean_jd[:380],
                ats_estimated_score=normalized["estimated_match_score"],
                score_breakdown=normalized["criteria_breakdown"],
                extracted_skills=normalized["required_skills_found"] + normalized["preferred_skills_found"],
                missing_information=normalized["required_skills_missing"],
                recommendations=[
                    {
                        "priority": r["priority"],
                        "category": r["area"],
                        "title": r["area"] or "Job alignment",
                        "detail": r["suggestion"],
                    }
                    for r in normalized["honest_recommendations"]
                ],
                match_details=normalized,
                overall_assessment=normalized["summary"],
                ats_disclaimer=ATS_ESTIMATE_DISCLAIMER,
                cache_key=cache_key,
                prompt_version="1.0.0",
                model_used=ai_result.model,
                ai_request_id=ai_result.metadata.get("request_id", ""),
            )
            meta = request_meta or {}
            record_audit_event(
                user=user,
                action=AuditAction.RESUME_MATCHED_JOB.value,
                ip_address=meta.get("ip_address"),
                user_agent=meta.get("user_agent", ""),
                metadata={
                    "resume_id": str(resume.id),
                    "analysis_id": str(analysis.id),
                    "job_description_hash": jd_hash[:16],
                    "model_used": ai_result.model,
                },
            )
        return {"analysis": analysis, "cached": False}

    def generate_improvements(
        self,
        *,
        user,
        resume_id,
        focus_area: str = "overall",
        target_role: str = "",
        job_description: str = "",
        additional_instructions: str = "",
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Generate non-destructive summary, bullet, and project improvement suggestions."""
        resume = self._get_ready_resume(user=user, resume_id=resume_id)
        norm_focus = (focus_area or "overall").strip().lower()
        if norm_focus not in RESUME_IMPROVE_FOCUS_AREAS:
            raise FileValidationError(
                f"Invalid focus_area '{norm_focus}'. Allowed: {', '.join(sorted(RESUME_IMPROVE_FOCUS_AREAS))}."
            )

        clean_role = neutralize_prompt_boundaries(target_role, max_chars=160)
        clean_jd = neutralize_prompt_boundaries(job_description, max_chars=4500)
        clean_instr = neutralize_prompt_boundaries(additional_instructions, max_chars=1000)
        resume_budget = max(4000, self._prompt_budget() - len(clean_jd) - len(clean_instr))
        safe_resume = neutralize_prompt_boundaries(resume.extracted_text, max_chars=resume_budget)

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="resume_improve",
            variables={
                "resume_content": safe_resume,
                "focus_area": norm_focus,
                "target_role": clean_role or "Not specified",
                "job_description": clean_jd or "None provided",
                "additional_instructions": clean_instr or "None",
            },
        )
        normalized = normalize_resume_improvements(ai_result.parsed_json)

        with transaction.atomic():
            ResumeDocument.objects.select_for_update().get(id=resume.id)
            next_ver = self._next_analysis_version(resume)
            analysis = ResumeAnalysis.objects.create(
                user=user,
                resume_document=resume,
                analysis_version=next_ver,
                analysis_type=ResumeAnalysisType.IMPROVEMENT.value,
                target_role=clean_role,
                improved_content=normalized,
                ats_disclaimer=ATS_ESTIMATE_DISCLAIMER,
                prompt_version="1.0.0",
                model_used=ai_result.model,
                ai_request_id=ai_result.metadata.get("request_id", ""),
            )
            meta = request_meta or {}
            record_audit_event(
                user=user,
                action=AuditAction.RESUME_IMPROVED.value,
                ip_address=meta.get("ip_address"),
                user_agent=meta.get("user_agent", ""),
                metadata={
                    "resume_id": str(resume.id),
                    "analysis_id": str(analysis.id),
                    "focus_area": norm_focus,
                    "model_used": ai_result.model,
                },
            )
        return {"analysis": analysis, "improvements": normalized}

    def list_history(self, *, user, resume_id, analysis_type: Optional[str] = None) -> List[ResumeAnalysis]:
        try:
            resume = ResumeDocument.objects.get(id=resume_id, user=user)
        except ResumeDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Resume document not found.") from exc
        qs = ResumeAnalysis.objects.filter(user=user, resume_document=resume).order_by("-analysis_version")
        if analysis_type:
            qs = qs.filter(analysis_type=analysis_type)
        return list(qs)

    def compare_resumes(
        self,
        *,
        user,
        resume_id,
        other_resume_id=None,
        version_a_id=None,
        version_b_id=None,
    ) -> Dict[str, Any]:
        """Compare either two uploaded resume documents OR two analysis versions of the same resume."""
        try:
            resume_a = ResumeDocument.objects.get(id=resume_id, user=user)
        except ResumeDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Primary resume document not found.") from exc

        if other_resume_id:
            try:
                resume_b = ResumeDocument.objects.get(id=other_resume_id, user=user)
            except ResumeDocument.DoesNotExist as exc:
                raise ResourceNotFoundError("Comparison resume document not found.") from exc
            latest_a = (
                ResumeAnalysis.objects.filter(
                    user=user, resume_document=resume_a, analysis_type=ResumeAnalysisType.QUALITY_ATS.value
                )
                .order_by("-analysis_version")
                .first()
            )
            latest_b = (
                ResumeAnalysis.objects.filter(
                    user=user, resume_document=resume_b, analysis_type=ResumeAnalysisType.QUALITY_ATS.value
                )
                .order_by("-analysis_version")
                .first()
            )
            skills_a = set(s.lower() for s in (latest_a.extracted_skills if latest_a else []))
            skills_b = set(s.lower() for s in (latest_b.extracted_skills if latest_b else []))
            diff = compute_deterministic_text_diff(resume_a.extracted_text, resume_b.extracted_text)
            return {
                "mode": "resume_documents",
                "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
                "left": {
                    "id": str(resume_a.id),
                    "title": resume_a.title,
                    "original_filename": resume_a.original_filename,
                    "version_number": resume_a.version_number,
                    "quality_score": latest_a.quality_score if latest_a else None,
                    "ats_estimated_score": latest_a.ats_estimated_score if latest_a else None,
                    "extracted_skills": latest_a.extracted_skills if latest_a else [],
                },
                "right": {
                    "id": str(resume_b.id),
                    "title": resume_b.title,
                    "original_filename": resume_b.original_filename,
                    "version_number": resume_b.version_number,
                    "quality_score": latest_b.quality_score if latest_b else None,
                    "ats_estimated_score": latest_b.ats_estimated_score if latest_b else None,
                    "extracted_skills": latest_b.extracted_skills if latest_b else [],
                },
                "score_deltas": {
                    "quality_score_delta": (
                        (latest_b.quality_score - latest_a.quality_score)
                        if latest_a and latest_b and latest_a.quality_score is not None and latest_b.quality_score is not None
                        else None
                    ),
                    "ats_estimated_score_delta": (
                        (latest_b.ats_estimated_score - latest_a.ats_estimated_score)
                        if latest_a and latest_b and latest_a.ats_estimated_score is not None and latest_b.ats_estimated_score is not None
                        else None
                    ),
                },
                "skills_added": sorted(skills_b - skills_a),
                "skills_removed": sorted(skills_a - skills_b),
                "skills_shared": sorted(skills_a & skills_b),
                "text_diff": diff,
            }

        analyses = list(
            ResumeAnalysis.objects.filter(
                user=user,
                resume_document=resume_a,
                analysis_type=ResumeAnalysisType.QUALITY_ATS.value,
            ).order_by("-analysis_version")
        )
        if version_a_id and version_b_id:
            a_obj = next((x for x in analyses if str(x.id) == str(version_a_id)), None)
            b_obj = next((x for x in analyses if str(x.id) == str(version_b_id)), None)
            if not a_obj or not b_obj:
                raise ResourceNotFoundError("Requested analysis versions were not found for this resume.")
        elif len(analyses) >= 2:
            b_obj, a_obj = analyses[0], analyses[1]
        else:
            raise FileValidationError(
                "At least two quality analyses or a second resume (`other_resume_id`) are required to compare."
            )

        return {
            "mode": "analysis_versions",
            "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
            "left": {
                "analysis_id": str(a_obj.id),
                "analysis_version": a_obj.analysis_version,
                "quality_score": a_obj.quality_score,
                "ats_estimated_score": a_obj.ats_estimated_score,
                "created_at": a_obj.created_at.isoformat(),
            },
            "right": {
                "analysis_id": str(b_obj.id),
                "analysis_version": b_obj.analysis_version,
                "quality_score": b_obj.quality_score,
                "ats_estimated_score": b_obj.ats_estimated_score,
                "created_at": b_obj.created_at.isoformat(),
            },
            "score_deltas": {
                "quality_score_delta": (
                    b_obj.quality_score - a_obj.quality_score
                    if a_obj.quality_score is not None and b_obj.quality_score is not None
                    else None
                ),
                "ats_estimated_score_delta": (
                    b_obj.ats_estimated_score - a_obj.ats_estimated_score
                    if a_obj.ats_estimated_score is not None and b_obj.ats_estimated_score is not None
                    else None
                ),
            },
        }

    def export_report(
        self,
        *,
        user,
        resume_id,
        analysis_id=None,
        export_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Export the latest (or specified) resume analysis report as Markdown or JSON."""
        try:
            resume = ResumeDocument.objects.get(id=resume_id, user=user)
        except ResumeDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Resume document not found.") from exc

        qs = ResumeAnalysis.objects.filter(user=user, resume_document=resume)
        analysis = qs.filter(id=analysis_id).first() if analysis_id else qs.order_by("-analysis_version").first()
        if analysis is None:
            raise ResourceNotFoundError("No analysis report exists for this resume yet.")

        fmt = (export_format or "markdown").strip().lower()
        if fmt == "json":
            return {
                "format": "json",
                "filename": f"resume-report-v{analysis.analysis_version}.json",
                "payload": {
                    "resume_id": str(resume.id),
                    "title": resume.title,
                    "original_filename": resume.original_filename,
                    "analysis_id": str(analysis.id),
                    "analysis_version": analysis.analysis_version,
                    "analysis_type": analysis.analysis_type,
                    "is_estimate": True,
                    "ats_disclaimer": analysis.ats_disclaimer or ATS_ESTIMATE_DISCLAIMER,
                    "quality_score": analysis.quality_score,
                    "ats_estimated_score": analysis.ats_estimated_score,
                    "score_breakdown": analysis.score_breakdown,
                    "extracted_skills": analysis.extracted_skills,
                    "strengths": analysis.strengths,
                    "missing_information": analysis.missing_information,
                    "weak_sections": analysis.weak_sections,
                    "recommendations": analysis.recommendations,
                    "improved_content": analysis.improved_content,
                    "match_details": analysis.match_details,
                    "overall_assessment": analysis.overall_assessment,
                    "model_used": analysis.model_used,
                    "prompt_version": analysis.prompt_version,
                    "created_at": analysis.created_at.isoformat(),
                },
            }

        md = render_resume_report_markdown(
            resume_title=resume.title,
            original_filename=resume.original_filename,
            analysis_version=analysis.analysis_version,
            analysis_type=analysis.analysis_type,
            quality_score=analysis.quality_score,
            ats_estimated_score=analysis.ats_estimated_score,
            score_breakdown=analysis.score_breakdown or {},
            missing_information=analysis.missing_information or [],
            weak_sections=analysis.weak_sections or [],
            recommendations=analysis.recommendations or [],
            match_details=analysis.match_details or None,
            ats_disclaimer=analysis.ats_disclaimer or ATS_ESTIMATE_DISCLAIMER,
        )
        return {
            "format": "markdown",
            "filename": f"resume-report-v{analysis.analysis_version}.md",
            "content": md,
        }
