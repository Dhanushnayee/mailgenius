"""Pure-Python structured exception classes for Phase 17 Document, Resume & Voice AI."""

from typing import Any, Dict, Optional


class DocumentAIError(Exception):
    """Base error with safe client-facing message, code, and HTTP status."""

    default_code = "document_ai_error"
    default_status = 400

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        http_status: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.http_status = http_status or self.default_status
        self.details = details or {}


class FileValidationError(DocumentAIError):
    default_code = "invalid_file"
    default_status = 400


class UnsafeFileError(FileValidationError):
    default_code = "unsafe_file_rejected"
    default_status = 400


class ExtractionError(DocumentAIError):
    default_code = "extraction_failed"
    default_status = 422


class ResourceNotFoundError(DocumentAIError):
    default_code = "not_found"
    default_status = 404


class ServiceUnavailableError(DocumentAIError):
    default_code = "service_unavailable"
    default_status = 503


class StoragePathError(DocumentAIError):
    default_code = "storage_error"
    default_status = 500
