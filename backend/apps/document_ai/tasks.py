"""Lightweight maintenance helpers for Phase 17 private file retention cleanup.

No Celery/Redis dependency is introduced; call `purge_expired_phase17_documents()` from a
management command or scheduled host cron job.
"""

import logging
from typing import Dict

from django.db import transaction
from django.utils import timezone

from apps.document_ai.models import AIDocument, ResumeDocument
from apps.document_ai.services.storage_service import schedule_private_file_deletion

logger = logging.getLogger("apps.document_ai.tasks")


def purge_expired_phase17_documents(*, batch_size: int = 100) -> Dict[str, int]:
    """Delete private ResumeDocument and AIDocument rows past their retention expiry."""
    now = timezone.now()
    deleted_resumes = 0
    deleted_docs = 0

    expired_resumes = list(
        ResumeDocument.objects.filter(retention_expires_at__lte=now).order_by("retention_expires_at")[:batch_size]
    )
    for resume in expired_resumes:
        with transaction.atomic():
            path = resume.private_storage_path
            resume.delete()
            schedule_private_file_deletion(path)
            deleted_resumes += 1

    expired_docs = list(
        AIDocument.objects.filter(retention_expires_at__lte=now).order_by("retention_expires_at")[:batch_size]
    )
    for doc in expired_docs:
        with transaction.atomic():
            path = doc.private_storage_path
            doc.delete()
            schedule_private_file_deletion(path)
            deleted_docs += 1

    if deleted_resumes or deleted_docs:
        logger.info(
            "phase17_retention_purge resumes=%d documents=%d",
            deleted_resumes,
            deleted_docs,
        )
    return {"deleted_resumes": deleted_resumes, "deleted_documents": deleted_docs}
