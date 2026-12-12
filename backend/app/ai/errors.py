"""AI error categories. Messages are fixed, user-safe strings: never provider text or content."""

from __future__ import annotations

from enum import StrEnum


class AIErrorCategory(StrEnum):
    NOT_CONFIGURED = "not_configured"
    AUTH = "auth"
    RATE_LIMITED = "rate_limited"  # transient per-minute limit; retried
    QUOTA_EXHAUSTED = "quota_exhausted"  # daily limit or no quota on this plan; not retried
    TIMEOUT = "timeout"
    NETWORK = "network"
    SERVER = "server"
    SAFETY_BLOCKED = "safety_blocked"
    INVALID_OUTPUT = "invalid_output"
    MODEL_UNAVAILABLE = "model_unavailable"
    BAD_REQUEST = "bad_request"


RETRYABLE: frozenset[AIErrorCategory] = frozenset(
    {
        AIErrorCategory.RATE_LIMITED,
        AIErrorCategory.TIMEOUT,
        AIErrorCategory.NETWORK,
        AIErrorCategory.SERVER,
    }
)

USER_MESSAGES: dict[AIErrorCategory, str] = {
    AIErrorCategory.NOT_CONFIGURED: "AI analysis isn't set up on this server yet.",
    AIErrorCategory.AUTH: "The AI service rejected this server's credentials.",
    AIErrorCategory.RATE_LIMITED: "The AI service is busy. Please try again in a minute.",
    AIErrorCategory.QUOTA_EXHAUSTED: (
        "This server has used up its AI allowance for now. Please try again later."
    ),
    AIErrorCategory.TIMEOUT: "The AI service took too long to respond.",
    AIErrorCategory.NETWORK: "Couldn't reach the AI service.",
    AIErrorCategory.SERVER: "The AI service had a temporary problem.",
    AIErrorCategory.SAFETY_BLOCKED: "The AI service declined to process this content.",
    AIErrorCategory.INVALID_OUTPUT: "The AI returned a result that failed our checks.",
    AIErrorCategory.MODEL_UNAVAILABLE: "The configured AI model isn't available to this server.",
    AIErrorCategory.BAD_REQUEST: "The request to the AI service was invalid.",
}


class AIError(Exception):
    """A categorised AI failure. ``detail`` is a short code-level hint safe to log (no content)."""

    def __init__(
        self,
        category: AIErrorCategory,
        *,
        detail: str = "",
        retry_after_s: float | None = None,
        status_code: int | None = None,
    ) -> None:
        self.category = category
        self.detail = detail
        self.retry_after_s = retry_after_s
        self.status_code = status_code
        super().__init__(f"{category.value}: {detail}" if detail else category.value)

    @property
    def user_message(self) -> str:
        return USER_MESSAGES[self.category]

    @property
    def retryable(self) -> bool:
        return self.category in RETRYABLE
