"""Provider-agnostic contracts and abstract base class for AI engine providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from apps.ai_engine.constants import AIFeatureCategory, AIProviderName


@dataclass(frozen=True)
class ProviderConfig:
    """Immutable server-side configuration passed to an AI provider."""

    provider_name: str
    enabled: bool
    api_key: str
    model: str
    timeout_seconds: int = 30
    max_retries: int = 2
    retry_backoff_seconds: float = 1.0
    max_output_tokens: int = 1024
    temperature: Optional[float] = 0.4
    max_input_chars: int = 20000

    def to_safe_summary(self) -> Dict[str, Any]:
        """Return non-secret configuration metadata safe for diagnostics and admin APIs."""
        return {
            "provider": self.provider_name,
            "enabled": self.enabled,
            "model": self.model,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "retry_backoff_seconds": self.retry_backoff_seconds,
            "max_output_tokens": self.max_output_tokens,
            "temperature": self.temperature,
            "max_input_chars": self.max_input_chars,
        }


@dataclass(frozen=True)
class AIGenerationRequest:
    """Normalized generation request passed from AIService to a provider implementation."""

    user_prompt: str
    system_instruction: Optional[str] = None
    feature: str = AIFeatureCategory.CORE_GENERATION.value
    prompt_name: str = ""
    prompt_version: str = ""
    model: Optional[str] = None
    max_output_tokens: Optional[int] = None
    temperature: Optional[float] = None
    expects_json: bool = False
    response_schema: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AIUsageMetrics:
    """Token accounting reported directly by the provider (None when unavailable)."""

    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None

    @property
    def is_available(self) -> bool:
        return (
            self.input_tokens is not None
            or self.output_tokens is not None
            or self.total_tokens is not None
        )

    def to_dict(self) -> Dict[str, Optional[int]]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True)
class AIGenerationResult:
    """Structured result returned by any BaseAIProvider implementation."""

    text: str
    provider: str = AIProviderName.GEMINI.value
    model: str = ""
    parsed_json: Optional[Any] = None
    usage: AIUsageMetrics = field(default_factory=AIUsageMetrics)
    duration_ms: int = 0
    finish_reason: Optional[str] = None
    attempt_count: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseAIProvider(ABC):
    """Abstract provider interface so future AI providers can plug in without changing callers."""

    provider_name: str = AIProviderName.GEMINI.value

    def __init__(self, config: ProviderConfig):
        self.config = config

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the provider is enabled and has valid server-side configuration."""

    @abstractmethod
    def validate_config(self) -> None:
        """Validate provider configuration and raise AIConfigurationError on misconfiguration."""

    @abstractmethod
    def generate(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute a synchronous generation call with retries, timeout, and structured errors."""

    @abstractmethod
    async def agenerate(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute an asynchronous generation call with retries, timeout, and structured errors."""

    @abstractmethod
    def test_connection(self, request: AIGenerationRequest) -> AIGenerationResult:
        """Execute a minimal real connectivity test against the provider."""
