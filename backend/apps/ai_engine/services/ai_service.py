"""Central reusable AI Engine service layer for MailGenius AI (Phase 09 foundation)."""

import time
from typing import Any, Dict, Optional
import uuid

from django.conf import settings

from apps.ai_engine.constants import (
    AIErrorCode,
    AIFeatureCategory,
    AIProviderName,
    AIRequestStatus,
    DEFAULT_GEMINI_MODEL,
    RECOMMENDED_GEMINI_MODELS,
    is_placeholder_api_key,
)
from apps.ai_engine.services.base_provider import (
    AIGenerationRequest,
    AIGenerationResult,
    BaseAIProvider,
    ProviderConfig,
)
from apps.ai_engine.services.exceptions import (
    AIConfigurationError,
    AIEngineError,
)
from apps.ai_engine.services.gemini_provider import GeminiProvider, is_google_genai_installed
from apps.ai_engine.services.prompt_manager import PromptManager
from apps.ai_engine.services.usage_tracker import AIUsageTracker


def build_default_provider_config() -> ProviderConfig:
    """Load centralized Gemini AI configuration strictly from Django settings."""
    return ProviderConfig(
        provider_name=AIProviderName.GEMINI.value,
        enabled=bool(getattr(settings, "AI_ENGINE_ENABLED", True)),
        api_key=str(getattr(settings, "GEMINI_API_KEY", "") or ""),
        model=str(getattr(settings, "GEMINI_MODEL", DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL),
        timeout_seconds=int(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 30)),
        max_retries=int(getattr(settings, "GEMINI_MAX_RETRIES", 2)),
        retry_backoff_seconds=float(getattr(settings, "GEMINI_RETRY_BACKOFF_SECONDS", 1.0)),
        max_output_tokens=int(getattr(settings, "GEMINI_MAX_OUTPUT_TOKENS", 1024)),
        temperature=float(getattr(settings, "GEMINI_TEMPERATURE", 0.4)),
        max_input_chars=int(getattr(settings, "GEMINI_MAX_INPUT_CHARS", 20000)),
    )


class AIService:
    """Reusable orchestration entry point for all server-side AI operations.

    Future phases (Phases 10-17) call `AIService.generate_text()`,
    `AIService.generate_structured()`, or `AIService.execute_prompt()` instead of
    talking to Gemini directly.
    """

    def __init__(
        self,
        *,
        provider: Optional[BaseAIProvider] = None,
        prompt_manager: Optional[PromptManager] = None,
        usage_tracker: Optional[AIUsageTracker] = None,
    ):
        if provider is None:
            config = build_default_provider_config()
            provider = GeminiProvider(config)
        self.provider = provider
        self.prompt_manager = prompt_manager or PromptManager(
            max_input_chars=self.provider.config.max_input_chars
        )
        self.usage_tracker = usage_tracker or AIUsageTracker()

    def get_status(self, user=None) -> Dict[str, Any]:
        """Return safe AI engine readiness metadata WITHOUT making an external Gemini call."""
        config = self.provider.config
        sdk_available = is_google_genai_installed()
        status_state = "ready"
        configuration_issue = None
        configured = True

        try:
            self.provider.validate_config()
            needs_sdk = (
                isinstance(self.provider, GeminiProvider)
                and getattr(self.provider, "_client", None) is None
            )
            if needs_sdk and not sdk_available:
                configured = False
                status_state = "sdk_missing"
                configuration_issue = (
                    "The official `google-genai` Python SDK is not installed in the backend environment."
                )
        except AIConfigurationError as exc:
            configured = False
            configuration_issue = exc.message
            if exc.code == AIErrorCode.DISABLED.value:
                status_state = "disabled"
            elif exc.code == AIErrorCode.NOT_CONFIGURED.value:
                status_state = "not_configured"
            else:
                status_state = "invalid_configuration"

        last_connection_test = (
            self.usage_tracker.get_last_connection_test(user) if user is not None else None
        )

        return {
            "provider": config.provider_name,
            "enabled": config.enabled,
            "configured": configured,
            "status": status_state,
            "model": config.model,
            "sdk_available": sdk_available,
            "configuration_issue": configuration_issue,
            "timeout_seconds": config.timeout_seconds,
            "max_retries": config.max_retries,
            "max_output_tokens": config.max_output_tokens,
            "max_input_chars": config.max_input_chars,
            "limits": {
                "daily_request_limit": self.usage_tracker.daily_request_limit,
                "monthly_token_limit": self.usage_tracker.monthly_token_limit,
            },
            "last_connection_test": last_connection_test,
        }

    def get_admin_config(self) -> Dict[str, Any]:
        """Return safe, non-secret AI configuration diagnostics for staff/admin users."""
        config = self.provider.config
        status_data = self.get_status(user=None)
        prompts = [
            {
                "name": definition.name,
                "version": definition.version,
                "category": definition.category,
                "expects_json": definition.expects_json,
                "required_variables": list(definition.required_variables),
            }
            for definition in self.prompt_manager.registry.list_prompts()
        ]
        return {
            **config.to_safe_summary(),
            "api_key_configured": not is_placeholder_api_key(config.api_key),
            "status": status_data["status"],
            "configured": status_data["configured"],
            "configuration_issue": status_data["configuration_issue"],
            "sdk_available": status_data["sdk_available"],
            "recommended_models": list(RECOMMENDED_GEMINI_MODELS),
            "limits": {
                "daily_request_limit": self.usage_tracker.daily_request_limit,
                "monthly_token_limit": self.usage_tracker.monthly_token_limit,
            },
            "registered_prompts": prompts,
        }

    def _execute_request(
        self,
        *,
        user,
        request: AIGenerationRequest,
        enforce_limits: bool = True,
    ) -> AIGenerationResult:
        """Run validation, quota check, provider execution, and single-row usage tracking."""
        target_model = (request.model or self.provider.config.model).strip()
        started_at = time.monotonic()

        if enforce_limits and user is not None:
            _feature_map = {
                AIFeatureCategory.EMAIL_GENERATION.value: "ai_email_generation",
                AIFeatureCategory.WRITING_IMPROVEMENT.value: "ai_writing_tools",
                AIFeatureCategory.SUBJECT_GENERATION.value: "ai_writing_tools",
                AIFeatureCategory.SMART_REPLY.value: "ai_writing_tools",
                AIFeatureCategory.SUMMARIZATION.value: "ai_writing_tools",
                AIFeatureCategory.TRANSLATION.value: "ai_writing_tools",
                AIFeatureCategory.RESUME_AI.value: "resume_ai",
                AIFeatureCategory.DOCUMENT_AI.value: "document_ai",
                AIFeatureCategory.VOICE_TO_EMAIL.value: "voice_to_email",
                AIFeatureCategory.FOLLOWUP_AI.value: "follow_ups",
            }
            entitlement_feature = _feature_map.get(request.feature)
            if entitlement_feature:
                from apps.billing.services.entitlement_service import EntitlementService

                EntitlementService().enforce_feature_if_plans_seeded(user, entitlement_feature)
            self.usage_tracker.check_user_limits(user)

        try:
            result = self.provider.generate(request)
        except AIEngineError as exc:
            duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
            if user is not None and getattr(user, "is_authenticated", False):
                self.usage_tracker.record_request(
                    user=user,
                    provider=self.provider.provider_name,
                    model=target_model,
                    feature=request.feature,
                    request_status=exc.request_status,
                    prompt_name=request.prompt_name,
                    prompt_version=request.prompt_version,
                    usage=None,
                    duration_ms=duration_ms,
                    error_code=exc.code,
                )
            raise

        if user is not None and getattr(user, "is_authenticated", False):
            ai_request = self.usage_tracker.record_request(
                user=user,
                provider=result.provider,
                model=result.model,
                feature=request.feature,
                request_status=AIRequestStatus.SUCCEEDED.value,
                prompt_name=request.prompt_name,
                prompt_version=request.prompt_version,
                usage=result.usage,
                duration_ms=result.duration_ms,
            )
            return AIGenerationResult(
                text=result.text,
                provider=result.provider,
                model=result.model,
                parsed_json=result.parsed_json,
                usage=result.usage,
                duration_ms=result.duration_ms,
                finish_reason=result.finish_reason,
                attempt_count=result.attempt_count,
                metadata={**result.metadata, "request_id": str(ai_request.id)},
            )

        return result

    def generate_text(
        self,
        *,
        user,
        user_input: str,
        system_instruction: Optional[str] = None,
        context: Optional[str] = None,
        feature: str = AIFeatureCategory.CORE_GENERATION.value,
        model: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> AIGenerationResult:
        """Generate validated plain text output through the configured AI provider."""
        rendered = self.prompt_manager.build_direct_prompt(
            user_input=user_input,
            system_instruction=system_instruction,
            context=context,
            feature=feature,
            expects_json=False,
            max_output_tokens=max_output_tokens,
        )
        request = AIGenerationRequest(
            user_prompt=rendered.user_prompt,
            system_instruction=rendered.system_instruction,
            feature=feature,
            model=model,
            max_output_tokens=rendered.max_output_tokens,
            temperature=temperature,
            expects_json=False,
        )
        return self._execute_request(user=user, request=request)

    def generate_structured(
        self,
        *,
        user,
        user_input: str,
        response_schema: Dict[str, Any],
        system_instruction: Optional[str] = None,
        context: Optional[str] = None,
        feature: str = AIFeatureCategory.CORE_GENERATION.value,
        model: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> AIGenerationResult:
        """Generate and schema-validate structured JSON output through the AI provider."""
        rendered = self.prompt_manager.build_direct_prompt(
            user_input=user_input,
            system_instruction=system_instruction,
            context=context,
            feature=feature,
            expects_json=True,
            response_schema=response_schema,
            max_output_tokens=max_output_tokens,
        )
        request = AIGenerationRequest(
            user_prompt=rendered.user_prompt,
            system_instruction=rendered.system_instruction,
            feature=feature,
            model=model,
            max_output_tokens=rendered.max_output_tokens,
            temperature=temperature,
            expects_json=True,
            response_schema=response_schema,
        )
        return self._execute_request(user=user, request=request)

    def execute_prompt(
        self,
        *,
        user,
        prompt_name: str,
        variables: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None,
        context: Optional[str] = None,
        model: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> AIGenerationResult:
        """Render a registered prompt template and execute it via the AI provider."""
        rendered = self.prompt_manager.render_registered(
            prompt_name,
            variables=variables,
            version=version,
            context=context,
        )
        request = AIGenerationRequest(
            user_prompt=rendered.user_prompt,
            system_instruction=rendered.system_instruction,
            feature=rendered.feature,
            prompt_name=rendered.prompt_name,
            prompt_version=rendered.prompt_version,
            model=model,
            max_output_tokens=max_output_tokens or rendered.max_output_tokens,
            temperature=temperature,
            expects_json=rendered.expects_json,
            response_schema=rendered.response_schema,
        )
        return self._execute_request(user=user, request=request)

    def transcribe_audio(
        self,
        *,
        user,
        audio_bytes: bytes,
        mime_type: str,
        language_hint: Optional[str] = None,
        model: Optional[str] = None,
        enforce_limits: bool = True,
    ) -> AIGenerationResult:
        """Transcribe audio bytes via the single configured AI provider with usage tracking."""
        if not hasattr(self.provider, "transcribe_audio"):
            raise AIConfigurationError(
                "Configured AI provider does not support server-side audio transcription.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            )

        target_model = (
            model
            or str(getattr(settings, "GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe") or "gemini-3.5-transcribe")
        ).strip()
        if enforce_limits and user is not None:
            self.usage_tracker.check_user_limits(user)

        language_note = (
            f" Primary spoken language hint: {language_hint}."
            if language_hint
            else ""
        )
        prompt = (
            "Generate an accurate verbatim transcript of the spoken audio. "
            "Do not invent words, translate away from the speaker's language, add commentary, "
            "or fabricate missing speech. If the audio is silent or unintelligible, return an empty message."
            f"{language_note}"
        )

        started_at = time.monotonic()
        try:
            result = self.provider.transcribe_audio(
                audio_bytes=audio_bytes,
                mime_type=mime_type,
                prompt=prompt,
                model=target_model,
                feature=AIFeatureCategory.VOICE_AI.value,
            )
        except AIEngineError as exc:
            duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
            if user is not None and getattr(user, "is_authenticated", False):
                self.usage_tracker.record_request(
                    user=user,
                    provider=self.provider.provider_name,
                    model=target_model,
                    feature=AIFeatureCategory.VOICE_AI.value,
                    request_status=exc.request_status,
                    prompt_name="voice_transcribe",
                    prompt_version="1.0.0",
                    usage=None,
                    duration_ms=duration_ms,
                    error_code=exc.code,
                )
            raise

        if user is not None and getattr(user, "is_authenticated", False):
            ai_request = self.usage_tracker.record_request(
                user=user,
                provider=result.provider,
                model=result.model,
                feature=AIFeatureCategory.VOICE_AI.value,
                request_status=AIRequestStatus.SUCCEEDED.value,
                prompt_name="voice_transcribe",
                prompt_version="1.0.0",
                usage=result.usage,
                duration_ms=result.duration_ms,
            )
            return AIGenerationResult(
                text=result.text,
                provider=result.provider,
                model=result.model,
                parsed_json=result.parsed_json,
                usage=result.usage,
                duration_ms=result.duration_ms,
                finish_reason=result.finish_reason,
                attempt_count=result.attempt_count,
                metadata={**result.metadata, "request_id": str(ai_request.id)},
            )
        return result

    def test_connection(self, user) -> Dict[str, Any]:
        """Perform a real minimal Gemini connectivity check and record usage metadata."""
        check_id = uuid.uuid4().hex[:12]
        result = self.execute_prompt(
            user=user,
            prompt_name="connectivity_ping",
            variables={"check_id": check_id},
        )
        return {
            "connected": True,
            "provider": result.provider,
            "model": result.model,
            "duration_ms": result.duration_ms,
            "attempt_count": result.attempt_count,
            "finish_reason": result.finish_reason,
            "usage": result.usage.to_dict(),
            "request_id": result.metadata.get("request_id"),
            "response_status": (
                result.parsed_json.get("status")
                if isinstance(result.parsed_json, dict)
                else "ok"
            ),
        }

