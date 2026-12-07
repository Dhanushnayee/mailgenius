"""Document upload, safe text extraction, chunking, search, status, and retention service."""

from datetime import timedelta
import logging
import os
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.document_ai.chunking import build_search_snippet, chunk_document_pages
from apps.document_ai.constants import ProcessingStatus
from apps.document_ai.exceptions import ExtractionError, FileValidationError, ResourceNotFoundError
from apps.document_ai.extractors import extract_document_text, validate_uploaded_file
from apps.document_ai.models import AIDocument, DocumentChunk
from apps.document_ai.services.storage_service import (
    delete_private_file,
    save_private_bytes,
    schedule_private_file_deletion,
)

logger = logging.getLogger("apps.document_ai.documents")


def _doc_limits() -> Dict[str, Any]:
    return {
        "max_bytes": int(getattr(settings, "DOCUMENT_AI_MAX_FILE_SIZE_MB", 15)) * 1024 * 1024,
        "max_pages": int(getattr(settings, "DOCUMENT_AI_MAX_PAGES", 100)),
        "max_chars": int(getattr(settings, "DOCUMENT_AI_MAX_EXTRACTED_CHARS", 250000)),
        "chunk_size": int(getattr(settings, "DOCUMENT_AI_CHUNK_SIZE", 1500)),
        "chunk_overlap": int(getattr(settings, "DOCUMENT_AI_CHUNK_OVERLAP", 200)),
        "storage_prefix": str(getattr(settings, "DOCUMENT_AI_STORAGE_PREFIX", "private_documents")),
        "retention_days": int(getattr(settings, "DOCUMENT_AI_DEFAULT_RETENTION_DAYS", 90)),
        "ocr_min_chars": int(getattr(settings, "DOCUMENT_AI_OCR_MIN_CHARS_PER_PAGE", 25)),
    }


class DocumentExtractionService:
    """Handles private document upload, format parsing, scanned-PDF detection, chunking, search & delete."""

    def get_owned_document(self, *, user, document_id) -> AIDocument:
        try:
            return AIDocument.objects.get(id=document_id, user=user)
        except AIDocument.DoesNotExist as exc:
            raise ResourceNotFoundError("Document not found.") from exc

    def upload_document(
        self,
        *,
        user,
        uploaded_file,
        title: str = "",
        retention_days: Optional[int] = None,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Validate, store privately, extract text, and create grounded retrieval chunks."""
        limits = _doc_limits()
        raw_bytes = uploaded_file.read()
        validated = validate_uploaded_file(
            filename=getattr(uploaded_file, "name", ""),
            data=raw_bytes,
            declared_mime=getattr(uploaded_file, "content_type", "") or "",
            max_size_bytes=limits["max_bytes"],
            mode="document",
        )

        from apps.billing.services.entitlement_service import EntitlementService

        entitlement_svc = EntitlementService()
        entitlement_svc.enforce_feature_if_plans_seeded(user, "document_ai")
        entitlement_svc.enforce_limit_if_plans_seeded(
            user,
            limit_key="document_ai_documents",
            current_usage=AIDocument.objects.filter(user=user).count(),
            increment=1,
        )
        entitlement_svc.enforce_storage_if_plans_seeded(user, additional_bytes=len(raw_bytes))

        duplicate_existing = (
            AIDocument.objects.filter(user=user, checksum=validated.checksum)
            .order_by("-uploaded_at")
            .first()
        )

        clean_title = (title or "").strip()[:200]
        if not clean_title:
            stem, _ = os.path.splitext(validated.sanitized_filename)
            clean_title = stem.replace("_", " ").strip()[:200] or "Untitled Document"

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
            raise ExtractionError("Could not extract readable text from the uploaded document.") from exc

        chunk_items = []
        if extraction.status == ProcessingStatus.COMPLETED.value and extraction.text:
            chunk_items = chunk_document_pages(
                extraction.pages,
                fallback_text=extraction.text,
                chunk_size=limits["chunk_size"],
                chunk_overlap=limits["chunk_overlap"],
            )

        now = timezone.now()
        try:
            with transaction.atomic():
                doc = AIDocument.objects.create(
                    user=user,
                    title=clean_title,
                    original_filename=validated.original_filename,
                    private_storage_path=storage_path,
                    mime_type=validated.mime_type,
                    file_size=validated.file_size,
                    checksum=validated.checksum,
                    document_type=validated.document_type,
                    processing_status=extraction.status,
                    page_count=extraction.page_count,
                    chunk_count=len(chunk_items),
                    extracted_text=extraction.text,
                    extracted_text_length=extraction.text_length,
                    extraction_warnings=extraction.warnings,
                    extraction_metadata=extraction.metadata,
                    error_code=extraction.error_code,
                    safe_error_message=extraction.safe_error_message,
                    retention_expires_at=retention_expires_at,
                    processed_at=now,
                )
                if chunk_items:
                    DocumentChunk.objects.bulk_create(
                        [
                            DocumentChunk(
                                document=doc,
                                user=user,
                                chunk_index=ch.chunk_index,
                                content=ch.content,
                                page_number=ch.page_number,
                                section_title=ch.section_title,
                                char_start=ch.char_start,
                                char_end=ch.char_end,
                                token_estimate=ch.token_estimate,
                            )
                            for ch in chunk_items
                        ],
                        batch_size=200,
                    )
                meta = request_meta or {}
                record_audit_event(
                    user=user,
                    action=AuditAction.DOCUMENT_UPLOADED.value,
                    ip_address=meta.get("ip_address"),
                    user_agent=meta.get("user_agent", ""),
                    metadata={
                        "document_id": str(doc.id),
                        "document_type": doc.document_type,
                        "file_size": doc.file_size,
                        "processing_status": doc.processing_status,
                        "chunk_count": doc.chunk_count,
                    },
                )
        except Exception:
            delete_private_file(storage_path)
            raise

        logger.info(
            "document_uploaded document_id=%s type=%s status=%s chunks=%d",
            doc.id,
            doc.document_type,
            doc.processing_status,
            doc.chunk_count,
        )
        return {
            "document": doc,
            "duplicate_warning": (
                {
                    "existing_document_id": str(duplicate_existing.id),
                    "existing_title": duplicate_existing.title,
                    "message": "An identical document checksum already exists in your library.",
                }
                if duplicate_existing is not None
                else None
            ),
        }

    def update_document(
        self,
        *,
        user,
        document_id,
        title: Optional[str] = None,
        retention_days: Optional[int] = None,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> AIDocument:
        doc = self.get_owned_document(user=user, document_id=document_id)
        fields = ["updated_at"]
        if title is not None:
            clean = title.strip()[:200]
            if not clean:
                raise FileValidationError("Document title cannot be empty.")
            doc.title = clean
            fields.append("title")
        if retention_days is not None:
            days = max(1, min(365, int(retention_days)))
            doc.retention_expires_at = timezone.now() + timedelta(days=days)
            fields.append("retention_expires_at")
        doc.save(update_fields=fields)
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.DOCUMENT_UPDATED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"document_id": str(doc.id), "fields": fields},
        )
        return doc

    def search_documents(
        self,
        *,
        user,
        query: str = "",
        document_type: str = "",
        status_filter: str = "",
        date_from=None,
        date_to=None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """Server-side owner-scoped document search with pagination and plain-text snippets."""
        qs = AIDocument.objects.filter(user=user)
        clean_q = (query or "").strip()[:200]
        if clean_q:
            qs = qs.filter(
                Q(title__icontains=clean_q)
                | Q(original_filename__icontains=clean_q)
                | Q(extracted_text__icontains=clean_q)
            )
        if document_type:
            qs = qs.filter(document_type=document_type.strip().lower())
        if status_filter:
            qs = qs.filter(processing_status=status_filter.strip().lower())
        if date_from is not None:
            qs = qs.filter(uploaded_at__date__gte=date_from)
        if date_to is not None:
            qs = qs.filter(uploaded_at__date__lte=date_to)

        page = max(1, int(page))
        page_size = max(1, min(50, int(page_size)))
        total = qs.count()
        offset = (page - 1) * page_size
        items: List[AIDocument] = list(qs.order_by("-uploaded_at")[offset : offset + page_size])

        results = []
        for doc in items:
            results.append(
                {
                    "document": doc,
                    "snippet": build_search_snippet(doc.extracted_text, clean_q),
                }
            )
        return {
            "count": total,
            "page": page,
            "page_size": page_size,
            "has_next": (offset + len(items)) < total,
            "results": results,
        }

    def delete_document(
        self,
        *,
        user,
        document_id,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> None:
        with transaction.atomic():
            doc = self.get_owned_document(user=user, document_id=document_id)
            storage_path = doc.private_storage_path
            did = str(doc.id)
            doc.delete()
            schedule_private_file_deletion(storage_path)
            meta = request_meta or {}
            record_audit_event(
                user=user,
                action=AuditAction.DOCUMENT_DELETED.value,
                ip_address=meta.get("ip_address"),
                user_agent=meta.get("user_agent", ""),
                metadata={"document_id": did},
            )
