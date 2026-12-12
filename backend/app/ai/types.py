"""Provider-neutral request/result types."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.ai.errors import AIError, AIErrorCategory


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0

    def __add__(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.thinking_tokens + other.thinking_tokens,
        )


@dataclass(frozen=True)
class StructuredRequest[T: BaseModel]:
    """One structured-output task.

    ``system`` and ``user`` are built by the prompt registry; ``user`` already wraps chat data in
    the untrusted ``<chat_data>`` block.
    """

    task: str
    prompt_name: str
    prompt_version: int
    system: str
    user: str
    schema: type[T]
    model: str
    temperature: float = 0.4
    max_output_tokens: int | None = None
    job_id: str | None = None
    # Extra deterministic checks (e.g. cited IDs exist). Problems returned here get the same single
    # repair attempt as schema/language failures. Each problem is a short line, no content.
    extra_checks: Callable[[T], list[str]] | None = None
    # Called before each retry wait (e.g. to show "rate limited, retrying in 8 s" on a job).
    on_retry: Callable[[AIError, float], Awaitable[None]] | None = None


@dataclass(frozen=True)
class StructuredResult[T: BaseModel]:
    value: T
    model: str
    model_version: str | None
    usage: TokenUsage
    attempts: int
    repaired: bool
    latency_ms: int


@dataclass(frozen=True)
class GeneratedImage:
    """Provider-generated image bytes and their declared media type."""

    data: bytes
    mime_type: str
    model: str
    latency_ms: int


@dataclass(frozen=True)
class CallRecord:
    """Telemetry for one HTTP call to the provider. Deliberately has no prompt/response fields."""

    task: str
    model: str
    prompt_name: str
    prompt_version: int
    attempt: int
    status: str  # "ok" | "error" | "invalid"
    latency_ms: int
    usage: TokenUsage = field(default_factory=TokenUsage)
    error_category: AIErrorCategory | None = None
    job_id: str | None = None


CallRecorder = Callable[[CallRecord], Awaitable[None]]


@dataclass(frozen=True)
class ModelInfo:
    id: str
    display_name: str | None
    supported_actions: tuple[str, ...]
    input_token_limit: int | None
    output_token_limit: int | None
