"""Voice-to-Email services: language catalog, optional server transcription, and draft generation."""

from typing import Any, Dict, Optional

from django.conf import settings

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.services.ai_service import AIService
from apps.document_ai.constants import (
    VOICE_EMAIL_FORMALITIES,
    VOICE_EMAIL_LENGTHS,
    VOICE_EMAIL_PURPOSES,
    VOICE_EMAIL_TONES,
    VOICE_LANGUAGE_BY_CODE,
    VOICE_PRIVACY_DISCLOSURE,
    VOICE_PURPOSE_MAP,
    VOICE_SPEECH_LANGUAGES,
)
from apps.document_ai.exceptions import FileValidationError, ServiceUnavailableError
from apps.document_ai.extractors import validate_uploaded_audio
from apps.document_ai.helpers import neutralize_prompt_boundaries, normalize_voice_email_draft


class VoiceTranscriptionService:
    """Language catalog and optional server-side audio transcription reusing AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def get_capabilities_and_languages(self) -> Dict[str, Any]:
        server_enabled = bool(getattr(settings, "VOICE_SERVER_TRANSCRIPTION_ENABLED", False))
        status_info = self.ai_service.get_status(user=None)
        server_ready = server_enabled and bool(status_info.get("configured"))
        return {
            "languages": list(VOICE_SPEECH_LANGUAGES),
            "purposes": [{"id": p["id"], "label": p["label"]} for p in VOICE_EMAIL_PURPOSES],
            "tones": sorted(VOICE_EMAIL_TONES),
            "formalities": sorted(VOICE_EMAIL_FORMALITIES),
            "lengths": sorted(VOICE_EMAIL_LENGTHS),
            "browser_speech_note": (
                "Browser Web Speech API availability varies by browser and operating system. "
                "When unsupported, you can paste or type your transcript directly."
            ),
            "privacy_disclosure": VOICE_PRIVACY_DISCLOSURE,
            "server_transcription": {
                "enabled": server_enabled,
                "configured": server_ready,
                "model": str(getattr(settings, "GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")),
                "max_audio_mb": int(getattr(settings, "VOICE_MAX_AUDIO_MB", 10)),
                "max_duration_seconds": int(getattr(settings, "VOICE_MAX_DURATION_SECONDS", 300)),
                "persists_audio": False,
            },
        }

    def transcribe_audio_upload(
        self,
        *,
        user,
        uploaded_file,
        language_code: str = "en-US",
        duration_seconds: Optional[float] = None,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Transcribe audio strictly on explicit request when server transcription is enabled.

        Audio bytes are held only in memory for the duration of the call, never persisted to disk
        or database, and cleared in `finally`.
        """
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(user, "voice_to_email")

        if not bool(getattr(settings, "VOICE_SERVER_TRANSCRIPTION_ENABLED", False)):
            raise ServiceUnavailableError(
                "Server-side audio transcription is disabled on this server. "
                "Use browser speech recognition or paste/type your transcript directly.",
                code="voice_server_transcription_disabled",
            )

        max_duration = int(getattr(settings, "VOICE_MAX_DURATION_SECONDS", 300))
        if duration_seconds is not None and float(duration_seconds) > max_duration:
            raise FileValidationError(
                f"Audio duration exceeds the maximum allowed limit of {max_duration} seconds."
            )

        lang_info = VOICE_LANGUAGE_BY_CODE.get(language_code or "en-US")
        if lang_info is None:
            raise FileValidationError(f"Unsupported language code '{language_code}'.")

        max_bytes = int(getattr(settings, "VOICE_MAX_AUDIO_MB", 10)) * 1024 * 1024
        raw_buf: Optional[bytearray] = None
        try:
            raw_bytes = uploaded_file.read()
            validated = validate_uploaded_audio(
                filename=getattr(uploaded_file, "name", "recording.webm"),
                data=raw_bytes,
                declared_mime=getattr(uploaded_file, "content_type", "") or "",
                max_size_bytes=max_bytes,
            )
            raw_buf = bytearray(raw_bytes)
            result = self.ai_service.transcribe_audio(
                user=user,
                audio_bytes=bytes(raw_buf),
                mime_type=validated["mime_type"],
                language_hint=f"{lang_info['name']} ({lang_info['code']})",
            )
        finally:
            if raw_buf is not None:
                for i in range(len(raw_buf)):
                    raw_buf[i] = 0
                raw_buf.clear()

        transcript_text = (result.text or "").strip()
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.VOICE_TRANSCRIBED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={
                "language_code": lang_info["code"],
                "file_size": validated["file_size"],
                "model_used": result.model,
                "audio_persisted": False,
            },
        )
        return {
            "transcript": transcript_text,
            "language_code": lang_info["code"],
            "language_name": lang_info["name"],
            "model_used": result.model,
            "ai_request_id": result.metadata.get("request_id", ""),
            "audio_persisted": False,
            "is_empty": not bool(transcript_text),
        }


class VoiceEmailDraftService:
    """Convert a user-reviewed voice transcript into a structured email draft via AIService.

    NEVER auto-sends any email. Drafts must be reviewed and inserted into the existing Compose editor.
    """

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def generate_email_from_transcript(
        self,
        *,
        user,
        transcript: str,
        purpose: str = "professional",
        tone: str = "professional",
        formality: str = "balanced",
        length: str = "medium",
        language_code: str = "en-US",
        recipient_context: str = "",
        additional_instructions: str = "",
        include_subject: bool = True,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(user, "voice_to_email")

        max_chars = int(getattr(settings, "VOICE_MAX_TRANSCRIPT_CHARS", 10000))
        clean_transcript = neutralize_prompt_boundaries(transcript, max_chars=max_chars)
        if len(clean_transcript) < 5:
            raise FileValidationError(
                "Transcript is empty or too short. Record or enter at least 5 characters before generating."
            )

        purpose_key = (purpose or "professional").strip().lower()
        purpose_meta = VOICE_PURPOSE_MAP.get(purpose_key)
        if purpose_meta is None:
            raise FileValidationError(f"Unsupported email purpose '{purpose_key}'.")

        tone_key = (tone or "professional").strip().lower()
        if tone_key not in VOICE_EMAIL_TONES:
            raise FileValidationError(f"Unsupported tone '{tone_key}'.")

        formality_key = (formality or "balanced").strip().lower()
        if formality_key not in VOICE_EMAIL_FORMALITIES:
            raise FileValidationError(f"Unsupported formality '{formality_key}'.")

        length_key = (length or "medium").strip().lower()
        if length_key not in VOICE_EMAIL_LENGTHS:
            raise FileValidationError(f"Unsupported length '{length_key}'.")

        lang_info = VOICE_LANGUAGE_BY_CODE.get(language_code or "en-US")
        if lang_info is None:
            raise FileValidationError(f"Unsupported language code '{language_code}'.")

        clean_recipient = neutralize_prompt_boundaries(recipient_context, max_chars=600)
        clean_instr = neutralize_prompt_boundaries(additional_instructions, max_chars=1000)

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="voice_email_generate",
            variables={
                "purpose_label": purpose_meta["label"],
                "purpose_guidance": purpose_meta["guidance"],
                "tone": tone_key,
                "formality": formality_key,
                "length": length_key,
                "language_name": lang_info["name"],
                "language_code": lang_info["code"],
                "include_subject": "Yes — generate a concise honest subject line."
                if include_subject
                else "No — leave subject empty.",
                "recipient_context": clean_recipient or "Not provided",
                "additional_instructions": clean_instr or "None",
                "transcript": clean_transcript,
            },
        )
        draft = normalize_voice_email_draft(
            ai_result.parsed_json,
            include_subject=include_subject,
            original_transcript=clean_transcript,
        )
        draft["purpose"] = purpose_key
        draft["tone"] = tone_key
        draft["formality"] = formality_key
        draft["length"] = length_key
        draft["language_code"] = lang_info["code"]
        draft["language_name"] = lang_info["name"]
        draft["model_used"] = ai_result.model
        draft["prompt_version"] = "1.0.0"
        draft["ai_request_id"] = ai_result.metadata.get("request_id", "")

        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.VOICE_EMAIL_GENERATED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={
                "purpose": purpose_key,
                "tone": tone_key,
                "language_code": lang_info["code"],
                "transcript_length": len(clean_transcript),
                "model_used": ai_result.model,
            },
        )
        return draft
