"""TEST DOUBLE — a scripted stand-in for ``google.genai.Client`` used only by unit tests.

It never produces analysis shown to users. Each call to ``aio.models.generate_content`` consumes
the next scripted outcome: a response (built from JSON text) or an exception to raise.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from google.genai import errors as genai_errors
from google.genai import types as genai_types


def response(
    text: str,
    *,
    finish: str = "STOP",
    input_tokens: int = 100,
    output_tokens: int = 20,
    thinking_tokens: int = 5,
    block_reason: str | None = None,
) -> genai_types.GenerateContentResponse:
    if block_reason is not None:
        return genai_types.GenerateContentResponse(
            candidates=[],
            prompt_feedback=genai_types.GenerateContentResponsePromptFeedback(
                block_reason=genai_types.BlockedReason(block_reason)
            ),
        )
    return genai_types.GenerateContentResponse(
        candidates=[
            genai_types.Candidate(
                content=genai_types.Content(role="model", parts=[genai_types.Part(text=text)]),
                finish_reason=genai_types.FinishReason(finish),
            )
        ],
        usage_metadata=genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=input_tokens,
            candidates_token_count=output_tokens,
            thoughts_token_count=thinking_tokens,
        ),
        model_version="fake-model-001",
    )


def api_error(
    code: int, status: str, details: list[dict[str, Any]] | None = None, message: str = "error"
) -> genai_errors.APIError:
    body = {"error": {"code": code, "status": status, "message": message, "details": details or []}}
    cls = genai_errors.ClientError if code < 500 else genai_errors.ServerError
    return cls(code, body)


def rate_limited(delay: str = "7s", *, daily: bool = False) -> genai_errors.APIError:
    quota_id = (
        "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
        if daily
        else ("GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    )
    return api_error(
        429,
        "RESOURCE_EXHAUSTED",
        [
            {
                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                "violations": [{"quotaId": quota_id}],
            },
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay},
        ],
    )


@dataclass
class _Models:
    outcomes: list[object]
    calls: list[dict[str, Any]] = field(default_factory=list)
    listed: list[genai_types.Model] = field(default_factory=list)

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        if not self.outcomes:
            raise AssertionError("fake client: no scripted outcome left")
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    async def list(self, *, config: Any = None) -> Any:
        async def pager() -> Any:
            for m in self.listed:
                yield m

        return pager()


@dataclass
class _Aio:
    models: _Models


class FakeGenaiClient:
    def __init__(self, outcomes: list[object] | None = None) -> None:
        self.aio = _Aio(_Models(list(outcomes or [])))

    @property
    def calls(self) -> list[dict[str, Any]]:
        return self.aio.models.calls
