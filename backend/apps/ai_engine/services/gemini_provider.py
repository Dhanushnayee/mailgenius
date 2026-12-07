"""Production-oriented Google Gemini provider built on the official google-genai SDK."""

import asyncio
import importlib.util
import logging
import random
import time
from typing import Any, Callable, Optional

from apps.ai_engine.constants import (
    AIErrorCode,
    AIProviderName,
    is_deprecated_gemini_model,
    is_gemini_4_series_model,
    is_placeholder_api_key,
)
from apps.ai_engine.services.base_provider import (
    AIGenerationRequest,
    AIGenerationResult,
    AIUsageMetrics,
    BaseAIProvider,
    ProviderConfig,
)
from apps.ai_engine.services.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIEngineError,
    AIModelUnavailableError,
    AINetworkError,
    AIProviderError,
    AIQuotaExceededError,
    AIRateLimitError,
    AITimeoutError,
    AIValidationError,
    sanitize_error_message,
)
from apps.ai_engine.services.response_parser import parse_and_validate_response

logger = logging.getLogger("apps.ai_engine.gemini")

_USER_AGENT = "aistudio-build"


def is_google_genai_installed() -> bool:
    """Return True if the official `google-genai` SDK is importable in this runtime."""
    return importlib.util.find_spec("google.genai") is not None


class GeminiProvider(BaseAIProvider):
    """Server-side Google Gemini API provider using the official `google-genai` SDK.

    Design guarantees:
    - Never logs or exposes the API key.
    - Never silently switches models when the configured model fails.
    - Rejects deprecated/retired Gemini models explicitly.
    - Omits deprecated sampling parameters (such as `temperature`) for `gemini-4-*` models.
    - Retries only transient timeout, network, 5xx, and retryable 429 failures with
      bounded exponential backoff and Retry-After respect.
    """

    provider_name = AIProviderName.GEMINI.value

    def __init__(
        self,
        config: ProviderConfig,
        *,
        client: Optional[Any] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        async_sleep_fn: Optional[Callable[[float], Any]] = None,
        jitter_fn: Callable[[float, float], float] = random.uniform,
    ):
        super().__init__(config)
        self._client = client
        self._sleep_fn = sleep_fn
        self._async_sleep_fn = async_sleep_fn or asyncio.sleep
        self._jitter_fn = jitter_fn

    def is_configured(self) -> bool:
        """Return True when enabled, non-placeholder key exists, and model is valid."""
        try:
            self.validate_config()
            return True
        except AIConfigurationError:
            return False

    def validate_config(self, *, override_model: Optional[str] = None) -> None:
        """Validate server-side Gemini configuration without exposing secrets."""
        if not self.config.enabled:
            raise AIConfigurationError(
                "AI engine is currently disabled by server configuration.",
                code=AIErrorCode.DISABLED.value,
            )

        if is_placeholder_api_key(self.config.api_key):
            raise AIConfigurationError(
                "Gemini API key is not configured on the server.",
                code=AIErrorCode.NOT_CONFIGURED.value,
            )

        target_model = (override_model or self.config.model or "").strip()
        if not target_model:
            raise AIConfigurationError(
                "Gemini model is not configured on the server.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            )

        if is_deprecated_gemini_model(target_model):
            raise AIConfigurationError(
                f"Configured Gemini model '{target_model}' is deprecated and unsupported. "
                "Update GEMINI_MODEL to a current model such as 'gemini-4-hydrogen'.",
                code=AIErrorCode.DEPRECATED_MODEL.value,
            )

        if self.config.timeout_seconds <= 0:
            raise AIConfigurationError(
                "GEMINI_TIMEOUT_SECONDS must be greater than zero.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            )

        if self.config.max_retries < 0:
            raise AIConfigurationError(
                "GEMINI_MAX_RETRIES cannot be negative.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            )

        if self.config.max_output_tokens <= 0:
            raise AIConfigurationError(
                "GEMINI_MAX_OUTPUT_TOKENS must be greater than zero.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            )

    def _get_client(self) -> Any:
        """Lazily initialize and reuse a single official `google.genai.Client` instance."""
        if self._client is not None:
            return self._client

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise AIConfigurationError(
                "The official Google Gen AI Python SDK (`google-genai`) is not installed.",
                code=AIErrorCode.INVALID_CONFIGURATION.value,
            ) from exc

        timeout_ms = int(self.config.timeout_seconds * 1000)
        http_options = types.HttpOptions(
            timeout=timeout_ms,
            headers={"User-Agent": _USER_AGENT},
        )
        self._client = genai.Client(
            api_key=self.config.api_key,
            http_options=http_options,
        )
        return self._client

    def _build_generate_config(
        self,
        request: AIGenerationRequest,
        *,
        target_model: str,
    ) -> Any:
        """Build `types.GenerateContentConfig` (or dict fallback for injected mock clients)."""
        config_kwargs = {}

        if request.system_instruction:
            config_kwargs["system_instruction"] = request.system_instruction

        max_tokens = request.max_output_tokens or self.config.max_output_tokens
        if max_tokens:
            config_kwargs["max_output_tokens"] = int(max_tokens)

        # Gemini 4 series models disallow legacy sampling args (`temperature`, `top_p`, `top_k`).
        if not is_gemini_4_series_model(target_model):
            temperature = (
                request.temperature
                if request.temperature is not None
                else self.config.temperature
            )
            if temperature is not None:
                config_kwargs["temperature"] = float(temperature)

        if request.expects_json:
            config_kwargs["response_mime_type"] = "application/json"

        try:
            from google.genai import types

            return types.GenerateContentConfig(**config_kwargs)
        except ImportError:
            return config_kwargs

    def _extract_usage(self, response: Any) -> AIUsageMetrics:
        """Extract provider-reported token metrics without inventing 0 for missing counts."""
        usage_meta = getattr(response, "usage_metadata", None)
        if usage_meta is None:
            return AIUsageMetrics()

        def _read_int(attr_name: str) -> Optional[int]:
            raw = (
                usage_meta.get(attr_name)
                if isinstance(usage_meta, dict)
                else getattr(usage_meta, attr_name, None)
            )
            if raw is None or isinstance(raw, bool):
                return None
            try:
                value = int(raw)
                return value if value >= 0 else None
            except (TypeError, ValueError):
                return None

        input_tokens = _read_int("prompt_token_count")
        output_tokens = _read_int("candidates_token_count")
        total_tokens = _read_int("total_token_count")
        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens

        return AIUsageMetrics(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    def _extract_raw_text(self, response: Any) -> Optional[str]:
        """Extract text content safely from a Gemini response object."""
        direct_text = getattr(response, "text", None)
        if isinstance(direct_text, str) and direct_text.strip():
            return direct_text

        candidates = getattr(response, "candidates", None) or []
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            parts = getattr(content, "parts", None) or []
            collected = []
            for part in parts:
                part_text = getattr(part, "text", None)
                if isinstance(part_text, str):
                    collected.append(part_text)
            if collected:
                return "".join(collected)
        return direct_text

    def _extract_finish_reason(self, response: Any) -> Optional[str]:
        candidates = getattr(response, "candidates", None) or []
        if not candidates:
            return None
        finish_reason = getattr(candidates[0], "finish_reason", None)
        return str(finish_reason) if finish_reason is not None else None

    def _extract_retry_after(self, exc: Exception) -> Optional[float]:
        """Inspect HTTP response headers on SDK exceptions for Retry-After seconds."""
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None) if response is not None else None
        if not headers:
            return None

        retry_after = None
        if hasattr(headers, "get"):
            retry_after = headers.get("Retry-After") or headers.get("retry-after")
        if retry_after is None:
            return None

        try:
            seconds = float(str(retry_after).strip())
            if seconds >= 0:
                return min(seconds, float(self.config.timeout_seconds))
        except (TypeError, ValueError):
            return None
        return None

    def _classify_exception(self, exc: Exception) -> AIEngineError:
        """Map raw SDK/network exceptions into structured, secret-safe AIEngineError subclasses."""
        if isinstance(exc, AIEngineError):
            return exc

        raw_msg = sanitize_error_message(str(exc))
        lower_msg = raw_msg.lower()
        status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if not isinstance(status_code, int):
            resp = getattr(exc, "response", None)
            resp_code = getattr(resp, "status_code", None) if resp is not None else None
            status_code = resp_code if isinstance(resp_code, int) else None

        retry_after = self._extract_retry_after(exc)

        if isinstance(exc, (TimeoutError, asyncio.TimeoutError)) or "timed out" in lower_msg or "timeout" in lower_msg:
            return AITimeoutError(
                "The Gemini API request timed out. Please retry shortly.",
                retry_after_seconds=retry_after,
            )

        if isinstance(exc, (ConnectionError, OSError)) or any(
            token in lower_msg
            for token in (
                "connection reset",
                "connection refused",
                "name or service not known",
                "temporary failure in name resolution",
                "network is unreachable",
                "dns",
            )
        ):
            return AINetworkError(
                "Unable to connect to the Gemini API due to a network error.",
                retry_after_seconds=retry_after,
            )

        if status_code in (401, 403) or any(
            token in lower_msg
            for token in ("api key not valid", "invalid api key", "permission denied", "unauthenticated")
        ):
            return AIAuthenticationError(
                "Gemini API authentication failed. Verify the server GEMINI_API_KEY configuration."
            )

        if status_code == 404 or "not found" in lower_msg or "is not supported for generatecontent" in lower_msg:
            return AIModelUnavailableError(
                "The configured Gemini model is unavailable or unsupported for content generation."
            )

        if status_code == 400 or "invalid argument" in lower_msg:
            return AIValidationError(
                "The Gemini API rejected the request parameters as invalid."
            )

        if status_code == 429 or "resource_exhausted" in lower_msg or "rate limit" in lower_msg or "quota" in lower_msg:
            if "quota" in lower_msg and "per day" in lower_msg:
                return AIQuotaExceededError(
                    "Gemini API quota has been exceeded for this project.",
                    retry_after_seconds=retry_after,
                )
            return AIRateLimitError(
                "Gemini API rate limit reached. Please retry shortly.",
                retry_after_seconds=retry_after,
            )

        if status_code is not None and 500 <= status_code < 600:
            return AIProviderError(
                "Gemini API experienced a temporary server error. Please retry shortly.",
                http_status=503,
                retryable=True,
                retry_after_seconds=retry_after,
            )

        if any(token in lower_msg for token in ("unavailable", "internal error", "service unavailable", "overloaded")):
            return AIProviderError(
                "Gemini API is temporarily unavailable. Please retry shortly.",
                http_status=503,
                retryable=True,
                retry_after_seconds=retry_after,
            )

        return AIProviderError(
            "Gemini API could not process the request.",
            retryable=False,
        )

    def _compute_backoff_seconds(self, attempt_index: int, error: AIEngineError) -> float:
        """Compute bounded exponential backoff respecting Retry-After when present."""
        if error.retry_after_seconds is not None:
            return min(error.retry_after_seconds, float(self.config.timeout_seconds))
        base = max(0.05, float(self.config.retry_backoff_seconds))
        exponential = base * (2**attempt_index)
        jitter = self._jitter_fn(0.0, min(0.25, base * 0.25))
        return min(exponential + jitter, float(self.config.timeout_seconds))

    def _finalize_response(
        self,
        response: Any,
        *,
        request: AIGenerationRequest,
        target_model: str,
        duration_ms: int,
        attempt_count: int,
    ) -> AIGenerationResult:
        raw_text = self._extract_raw_text(response)
        normalized_text, parsed_json = parse_and_validate_response(
            raw_text,
            expects_json=request.expects_json,
            response_schema=request.response_schema,
        )
        usage = self._extract_usage(response)
        finish_reason = self._extract_finish_reason(response)
        return AIGenerationResult(
            text=normalized_text,
            provider=self.provider_name,
            model=target_model,
            parsed_json=parsed_json,
            usage=usage,
            duration_ms=duration_ms,
            finish_reason=finish_reason,
            attempt_count=attempt_count,
        )

    def generate(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute a synchronous Gemini generation call with bounded retries."""
        target_model = (request.model or self.config.model).strip()
        self.validate_config(override_model=target_model)
        client = self._get_client()
        gen_config = self._build_generate_config(request, target_model=target_model)

        started_at = time.monotonic()
        max_attempts = 1 + int(self.config.max_retries)
        last_error: Optional[AIEngineError] = None

        for attempt in range(max_attempts):
            try:
                response = client.models.generate_content(
                    model=target_model,
                    contents=request.user_prompt,
                    config=gen_config,
                )
                duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
                result = self._finalize_response(
                    response,
                    request=request,
                    target_model=target_model,
                    duration_ms=duration_ms,
                    attempt_count=attempt + 1,
                )
                logger.info(
                    "ai_generation_succeeded provider=%s model=%s feature=%s attempts=%d duration_ms=%d",
                    self.provider_name,
                    target_model,
                    request.feature,
                    attempt + 1,
                    duration_ms,
                )
                return result
            except Exception as exc:
                mapped_error = self._classify_exception(exc)
                last_error = mapped_error
                is_last_attempt = attempt >= (max_attempts - 1)
                if not mapped_error.retryable or is_last_attempt:
                    duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
                    logger.warning(
                        "ai_generation_failed provider=%s model=%s feature=%s attempts=%d duration_ms=%d code=%s",
                        self.provider_name,
                        target_model,
                        request.feature,
                        attempt + 1,
                        duration_ms,
                        mapped_error.code,
                    )
                    raise mapped_error from exc

                delay = self._compute_backoff_seconds(attempt, mapped_error)
                logger.info(
                    "ai_generation_retrying provider=%s model=%s feature=%s attempt=%d delay_s=%.2f code=%s",
                    self.provider_name,
                    target_model,
                    request.feature,
                    attempt + 1,
                    delay,
                    mapped_error.code,
                )
                self._sleep_fn(delay)

        raise last_error or AIProviderError()

    async def agenerate(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute an asynchronous Gemini generation call with bounded retries."""
        target_model = (request.model or self.config.model).strip()
        self.validate_config(override_model=target_model)
        client = self._get_client()
        gen_config = self._build_generate_config(request, target_model=target_model)

        started_at = time.monotonic()
        max_attempts = 1 + int(self.config.max_retries)
        last_error: Optional[AIEngineError] = None

        for attempt in range(max_attempts):
            try:
                aio_client = getattr(client, "aio", None)
                if aio_client is not None and hasattr(aio_client, "models"):
                    response = await aio_client.models.generate_content(
                        model=target_model,
                        contents=request.user_prompt,
                        config=gen_config,
                    )
                else:
                    response = await asyncio.to_thread(
                        client.models.generate_content,
                        model=target_model,
                        contents=request.user_prompt,
                        config=gen_config,
                    )
                duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
                return self._finalize_response(
                    response,
                    request=request,
                    target_model=target_model,
                    duration_ms=duration_ms,
                    attempt_count=attempt + 1,
                )
            except Exception as exc:
                mapped_error = self._classify_exception(exc)
                last_error = mapped_error
                is_last_attempt = attempt >= (max_attempts - 1)
                if not mapped_error.retryable or is_last_attempt:
                    raise mapped_error from exc

                delay = self._compute_backoff_seconds(attempt, mapped_error)
                await self._async_sleep_fn(delay)

        raise last_error or AIProviderError()

    def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        prompt: str,
        model: Optional[str] = None,
        feature: str = "voice_ai",
    ) -> AIGenerationResult:
        """Transcribe uploaded audio bytes through the existing official Gemini client."""
        if not isinstance(audio_bytes, (bytes, bytearray)) or len(audio_bytes) == 0:
            raise AIValidationError("Audio payload cannot be empty.")

        target_model = (model or "gemini-3.5-transcribe").strip()
        self.validate_config(override_model=target_model)
        client = self._get_client()

        try:
            from google.genai import types

            audio_part = types.Part.from_bytes(
                data=bytes(audio_bytes),
                mime_type=mime_type,
            )
            contents = [prompt, audio_part]
            gen_config = types.GenerateContentConfig(
                max_output_tokens=int(self.config.max_output_tokens or 2048),
            )
        except ImportError:
            # Support injected mock clients in offline unit test suites.
            contents = [
                prompt,
                {"mime_type": mime_type, "byte_length": len(audio_bytes)},
            ]
            gen_config = {"max_output_tokens": int(self.config.max_output_tokens or 2048)}

        started_at = time.monotonic()
        max_attempts = 1 + int(self.config.max_retries)
        last_error: Optional[AIEngineError] = None
        dummy_req = AIGenerationRequest(
            user_prompt=prompt,
            feature=feature,
            model=target_model,
            expects_json=False,
        )

        for attempt in range(max_attempts):
            try:
                response = client.models.generate_content(
                    model=target_model,
                    contents=contents,
                    config=gen_config,
                )
                duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
                result = self._finalize_response(
                    response,
                    request=dummy_req,
                    target_model=target_model,
                    duration_ms=duration_ms,
                    attempt_count=attempt + 1,
                )
                logger.info(
                    "ai_audio_transcription_succeeded provider=%s model=%s feature=%s attempts=%d duration_ms=%d",
                    self.provider_name,
                    target_model,
                    feature,
                    attempt + 1,
                    duration_ms,
                )
                return result
            except Exception as exc:
                mapped_error = self._classify_exception(exc)
                last_error = mapped_error
                is_last_attempt = attempt >= (max_attempts - 1)
                if not mapped_error.retryable or is_last_attempt:
                    duration_ms = max(1, int((time.monotonic() - started_at) * 1000))
                    logger.warning(
                        "ai_audio_transcription_failed provider=%s model=%s feature=%s attempts=%d duration_ms=%d code=%s",
                        self.provider_name,
                        target_model,
                        feature,
                        attempt + 1,
                        duration_ms,
                        mapped_error.code,
                    )
                    raise mapped_error from exc
                delay = self._compute_backoff_seconds(attempt, mapped_error)
                self._sleep_fn(delay)

        raise last_error or AIProviderError()

    def test_connection(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute a real minimal connectivity check against the configured Gemini model."""
        return self.generate(request)

