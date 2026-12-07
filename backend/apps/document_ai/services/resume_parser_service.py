"""Resume upload, text extraction, version lineage, profile parsing, and corrections service."""

from datetime import timedelta
import logging
import os
from typing import Any, Dict, Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.services.ai_service import AIService
from apps.document_ai.constants import ProcessingStatus
from apps.document_ai.exceptions import ExtractionError, FileValidationError, ResourceNotFoundError
from apps.document_ai.extractors import extract_document_text, validate_uploaded_file
from apps.document_ai.helpers import (
    neutralize_prompt_boundaries,
    normalize_resume_structured_data,
)
from apps.document_ai.models import ResumeDocument
from apps.document_ai.services.storage_service import (
    delete_private_file,
    save_private_bytes,
    schedule_private_file_deletion,
)

logger = logging.getLogger("apps.document_ai.resume")


def _resume_limits() -> Dict[str, Any]:
    return {
        "max_bytes": int(getattr(settings, "RESUME_AI_MAX_FILE_SIZE_MB", 10)) * 1024 * 1024,
        "max_pages": int(getattr(settings, "RESUME_AI_MAX_PAGES", 20)),
        "max_chars": int(getattr(settings, "RESUME_AI_MAX_EXTRACTED_CHARS", 80000)),
        "prompt_budget": int(getattr(settings, "DOCUMENT_AI_PROMPT_CHAR_BUDGET", 14000)),
        "storage_prefix": str(getattr(settings, "RESUME_AI_STORAGE_PREFIX", "private_resumes")),
        "retention_days": int(getattr(settings, "RESUME_AI_DEFAULT_RETENTION_DAYS", 90)),
        "ocr_min_chars": int(getattr(settings, "DOCUMENT_AI_OCR_MIN_CHARS_PER_PAGE", 25)),
    }


class ResumeParserService:
    """Handles private resume upload, text extraction, structured AI parsing, and edits."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def get_owned_resume(self, *, user, resume_id) -> ResumeDocument:
        try:
            return ResumeDocument.objects.get(id=resume_id, user=user)
        except ResumeDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Resume document not found.") from exc

    def upload_resume(
        self,
        *,
        user,
        uploaded_file,
        title: str = "",
        parent_resume_id=None,
        retention_days: Optional[int] = None,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Validate, privately persist, and extract text from an uploaded resume (no AI call yet)."""
        limits = _resume_limits()
        raw_bytes = uploaded_file.read()
        validated = validate_uploaded_file(
            filename=getattr(uploaded_file, "name", ""),
            data=raw_bytes,
            declared_mime=getattr(uploaded_file, "content_type", "") or "",
            max_size_bytes=limits["max_bytes"],
            mode="resume",
        )

        from apps.billing.services.entitlement_service import EntitlementService

        entitlement_svc = EntitlementService()
        entitlement_svc.enforce_feature_if_plans_seeded(user, "resume_ai")
        entitlement_svc.enforce_limit_if_plans_seeded(
            user,
            limit_key="resume_ai_resumes",
            current_usage=ResumeDocument.objects.filter(user=user).count(),
            increment=1,
        )
        entitlement_svc.enforce_storage_if_plans_seeded(user, additional_bytes=len(raw_bytes))

        duplicate_existing = (
            ResumeDocument.objects.filter(user=user, file_checksum=validated.checksum)
            .order_by("-uploaded_at")
            .first()
        )

        parent_resume = None
        version_number = 1
        if parent_resume_id:
            parent_resume = self.get_owned_resume(user=user, resume_id=parent_resume_id)
            root_id = parent_resume.parent_resume_id or parent_resume.id
            max_ver = (
                ResumeDocument.objects.filter(user=user, parent_resume_id=root_id).aggregate(
                    m=Max("version_number")
                )["m"]
                or parent_resume.version_number
            )
            version_number = int(max_ver) + 1

        clean_title = (title or "").strip()[:200]
        if not clean_title:
            stem, _ = os.path.splitext(validated.sanitized_filename)
            clean_title = stem.replace("_", " ").strip()[:200] or "Untitled Resume"

        eff_retention = limits["retention_days"] if retention_days is None else max(1, min(365, int(retention_days)))
        retention_expires_at = timezone.now() + timedelta(days=eff_retention)

        storage_path = save_private_bytes(
            prefix=limits["storage_prefix"],
            user_id=user.id,
            extension=validated.extension,
            data=raw_bytes,
        )

        try:
            extraction = extract_document_text(
                data=raw_bytes,
                extension=validated.extension,
                max_pages=limits["max_pages"],
                max_chars=limits["max_chars"],
                ocr_min_chars_per_page=limits["ocr_min_chars"],
            )
        except Exception as exc:
            delete_private_file(storage_path)
            if isinstance(exc, (FileValidationError, ExtractionError)):
                raise
            raise ExtractionError("Could not extract readable text from the uploaded resume.") from exc

        now = timezone.now()
        try:
            with transaction.atomic():
                resume = ResumeDocument.objects.create(
                    user=user,
                    title=clean_title,
                    original_filename=validated.original_filename,
                    private_storage_path=storage_path,
                    mime_type=validated.mime_type,
                    file_size=validated.file_size,
                    file_checksum=validated.checksum,
                    processing_status=extraction.status,
                    page_count=extraction.page_count,
                    extracted_text=extraction.text,
                    extracted_text_length=extraction.text_length,
                    extraction_warnings=extraction.warnings,
                    extraction_metadata=extraction.metadata,
                    error_code=extraction.error_code,
                    safe_error_message=extraction.safe_error_message,
                    parent_resume=parent_resume,
                    version_number=version_number,
                    retention_expires_at=retention_expires_at,
                    processed_at=now,
                )
                meta = request_meta or {}
                record_audit_event(
                    user=user,
                    action=AuditAction.RESUME_UPLOADED.value,
                    ip_address=meta.get("ip_address"),
                    user_agent=meta.get("user_agent", ""),
                    metadata={
                        "resume_id": str(resume.id),
                        "file_size": resume.file_size,
                        "mime_type": resume.mime_type,
                        "processing_status": resume.processing_status,
                        "version_number": resume.version_number,
                    },
                )
        except Exception:
            delete_private_file(storage_path)
            raise

        logger.info(
            "resume_uploaded resume_id=%s status=%s chars=%d",
            resume.id,
            resume.processing_status,
            resume.extracted_text_length,
        )
        return {
            "resume": resume,
            "duplicate_warning": (
                {
                    "existing_resume_id": str(duplicate_existing.id),
                    "existing_title": duplicate_existing.title,
                    "message": "An identical resume file checksum already exists in your library.",
                }
                if duplicate_existing is not None
                else None
            ),
        }

    def parse_structured_profile(
        self,
        *,
        user,
        resume_id,
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Explicit user-triggered structured resume profile extraction via Gemini AIService."""
        resume = self.get_owned_resume(user=user, resume_id=resume_id)
        if resume.processing_status != ProcessingStatus.COMPLETED.value or not resume.extracted_text.strip():
            raise ExtractionError(
                resume.safe_error_message
                or "Resume text extraction is incomplete; structured parsing cannot run.",
                code=resume.error_code or "extraction_incomplete",
            )

        if resume.structured_data and not force_refresh:
            return {
                "resume": resume,
                "structured_data": resume.structured_data,
                "cached": True,
                "model_used": resume.extraction_metadata.get("parse_model_used", ""),
                "prompt_version": "1.0.0",
            }

        limits = _resume_limits()
        safe_content = neutralize_prompt_boundaries(
            resume.extracted_text, max_chars=limits["prompt_budget"]
        )
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="resume_parse",
            variables={"resume_content": safe_content},
        )
        normalized = normalize_resume_structured_data(ai_result.parsed_json)

        resume.structured_data = normalized
        resume.uncertain_fields = normalized.get("uncertain_fields", [])
        resume.extraction_metadata = {
            **(resume.extraction_metadata or {}),
            "parse_model_used": ai_result.model,
            "parse_prompt_version": "1.0.0",
            "parse_ai_request_id": ai_result.metadata.get("request_id", ""),
            "parsed_at": timezone.now().isoformat(),
        }
        resume.save(
            update_fields=[
                "structured_data",
                "uncertain_fields",
                "extraction_metadata",
                "updated_at",
            ]
        )

        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.RESUME_PARSED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"resume_id": str(resume.id), "model_used": ai_result.model},
        )
        return {
            "resume": resume,
            "structured_data": normalized,
            "cached": False,
            "model_used": ai_result.model,
            "prompt_version": "1.0.0",
            "ai_request_id": ai_result.metadata.get("request_id", ""),
        }

    def update_resume(
        self,
        *,
        user,
        resume_id,
        title: Optional[str] = None,
        user_corrected_data: Optional[Dict[str, Any]] = None,
        retention_days: Optional[int] = None,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> ResumeDocument:
        """Rename a resume, save user-edited profile corrections without destroying extracted facts, or update retention."""
        resume = self.get_owned_resume(user=user, resume_id=resume_id)
        updated_fields = ["updated_at"]

        if title is not None:
            clean_title = title.strip()[:200]
            if not clean_title:
                raise FileValidationError("Resume title cannot be empty.")
            resume.title = clean_title
            updated_fields.append("title")

        if user_corrected_data is not None:
            normalized_corr = normalize_resume_structured_data(user_corrected_data)
            normalized_corr["data_origin"] = "user_corrected"
            resume.user_corrected_data = normalized_corr
            updated_fields.append("user_corrected_data")

        if retention_days is not None:
            days = max(1, min(365, int(retention_days)))
            resume.retention_expires_at = timezone.now() + timedelta(days=days)
            updated_fields.append("retention_expires_at")

        resume.save(update_fields=updated_fields)
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.RESUME_UPDATED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"resume_id": str(resume.id), "fields": updated_fields},
        )
        return resume

    def delete_resume(
        self,
        *,
        user,
        resume_id,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> None:
        """Delete an owner-scoped resume, its analyses, and schedule private storage cleanup."""
        with transaction.atomic():
            resume = self.get_owned_resume(user=user, resume_id=resume_id)
            storage_path = resume.private_storage_path
            rid = str(resume.id)
            resume.delete()
            schedule_private_file_deletion(storage_path)
            meta = request_meta or {}
            record_audit_event(
                user=user,
                action=AuditAction.RESUME_DELETED.value,
                ip_address=meta.get("ip_address"),
                user_agent=meta.get("user_agent", ""),
                metadata={"resume_id": rid},
            )
