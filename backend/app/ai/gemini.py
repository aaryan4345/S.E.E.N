"""Gemini implementation of ``LLMProvider`` using the official ``google-genai`` SDK.

Guarantees:
- Structured JSON output (``response_json_schema``), always re-validated with Pydantic here.
- One repair attempt when output fails validation or the English-only check; then a clear
  ``INVALID_OUTPUT`` error. Never a fabricated fallback.
- Transient failures (per-minute rate limit, 5xx, timeouts, network) are retried with exponential
  backoff + jitter, honouring Google's ``RetryInfo`` delay. Daily/plan quota exhaustion is not.
- Every HTTP attempt is reported to the telemetry recorder: counts and timings only.
- The API key lives only inside the SDK client. Logs carry task/model/status/tokens, never text.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError

from app.ai.errors import AIError, AIErrorCategory
from app.ai.language import LanguageIssue, find_language_issues
from app.ai.schema import serving_schema
from app.ai.types import (
    CallRecord,
    CallRecorder,
    GeneratedImage,
    ModelInfo,
    StructuredRequest,
    StructuredResult,
    TokenUsage,
)
from app.core.config import Settings
from app.core.logging import log_fields

try:  # The SDK uses the httpx2 fork when installed; catch both.
    import httpx2

    _TIMEOUT_EXC: tuple[type[BaseException], ...] = (
        httpx.TimeoutException,
        httpx2.TimeoutException,
        TimeoutError,
    )
    _NETWORK_EXC: tuple[type[BaseException], ...] = (httpx.TransportError, httpx2.TransportError)
except ImportError:  # pragma: no cover - depends on SDK extras
    _TIMEOUT_EXC = (httpx.TimeoutException, TimeoutError)
    _NETWORK_EXC = (httpx.TransportError,)

logger = logging.getLogger("app.ai")

_SAFETY_FINISH = frozenset(
    {
        "SAFETY",
        "PROHIBITED_CONTENT",
        "BLOCKLIST",
        "SPII",
        "RECITATION",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "MODEL_ARMOR",
    }
)
_RETRY_DELAY = re.compile(r"^(\d+(?:\.\d+)?)s$")
_BACKOFF_BASE_S = 2.0
_BACKOFF_CAP_S = 60.0
_MAX_REPAIR_ERRORS = 12

Sleep = Callable[[float], Awaitable[None]]


# --------------------------------------------------------------------------------------------
# Error classification
# --------------------------------------------------------------------------------------------


def _details_list(error: genai_errors.APIError) -> list[dict[str, Any]]:
    body = error.details if isinstance(error.details, dict) else {}
    inner = body.get("error", body)
    details = inner.get("details") if isinstance(inner, dict) else None
    return [d for d in details or [] if isinstance(d, dict)]


def _retry_delay_s(details: list[dict[str, Any]]) -> float | None:
    for d in details:
        if str(d.get("@type", "")).endswith("google.rpc.RetryInfo"):
            match = _RETRY_DELAY.match(str(d.get("retryDelay", "")))
            if match:
                return float(match.group(1))
    return None


def _quota_ids(details: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    for d in details:
        if str(d.get("@type", "")).endswith("google.rpc.QuotaFailure"):
            ids += [str(v.get("quotaId", "")) for v in d.get("violations") or []]
    return ids


def _reasons(details: list[dict[str, Any]]) -> set[str]:
    return {str(d["reason"]) for d in details if d.get("reason")}


def classify_api_error(error: genai_errors.APIError, *, max_retry_wait_s: float) -> AIError:
    code = int(error.code or 0)
    status = str(error.status or "")
    details = _details_list(error)
    message = str(error.message or "")

    def make(category: AIErrorCategory, retry_after: float | None = None) -> AIError:
        return AIError(
            category, detail=f"{code} {status}".strip(), retry_after_s=retry_after, status_code=code
        )

    if code == 429 or status == "RESOURCE_EXHAUSTED":
        delay = _retry_delay_s(details)
        daily = any("PerDay" in q for q in _quota_ids(details))
        if daily or (delay is not None and delay > max_retry_wait_s):
            return make(AIErrorCategory.QUOTA_EXHAUSTED, delay)
        return make(AIErrorCategory.RATE_LIMITED, delay)
    if code in (401, 403) or "API_KEY_INVALID" in _reasons(details) or "API key" in message:
        return make(AIErrorCategory.AUTH)
    if code == 404:
        return make(AIErrorCategory.MODEL_UNAVAILABLE)
    if code in (408, 499, 504):
        return make(AIErrorCategory.TIMEOUT)
    if code >= 500:
        return make(AIErrorCategory.SERVER)
    return make(AIErrorCategory.BAD_REQUEST)


# --------------------------------------------------------------------------------------------
# Response inspection
# --------------------------------------------------------------------------------------------


def _usage(response: genai_types.GenerateContentResponse) -> TokenUsage:
    meta = response.usage_metadata
    if meta is None:
        return TokenUsage()
    return TokenUsage(
        input_tokens=meta.prompt_token_count or 0,
        output_tokens=meta.candidates_token_count or 0,
        thinking_tokens=meta.thoughts_token_count or 0,
    )


def _enum_name(value: object) -> str:
    return str(getattr(value, "name", value) or "")


def _response_problem(response: genai_types.GenerateContentResponse) -> AIError | None:
    """Detect blocked or truncated responses before trying to parse them."""
    feedback = response.prompt_feedback
    if feedback is not None and feedback.block_reason is not None:
        return AIError(
            AIErrorCategory.SAFETY_BLOCKED, detail=f"prompt {_enum_name(feedback.block_reason)}"
        )
    if not response.candidates:
        return AIError(AIErrorCategory.INVALID_OUTPUT, detail="no candidates")
    finish = _enum_name(response.candidates[0].finish_reason)
    if finish in _SAFETY_FINISH:
        return AIError(AIErrorCategory.SAFETY_BLOCKED, detail=f"finish {finish}")
    if finish == "MAX_TOKENS":
        return AIError(AIErrorCategory.INVALID_OUTPUT, detail="output truncated (MAX_TOKENS)")
    return None


def _validation_summary(error: ValidationError) -> list[str]:
    """Field paths + messages only (``include_input=False``: no content echoed back or logged)."""
    lines: list[str] = []
    for item in error.errors(include_input=False, include_url=False)[:_MAX_REPAIR_ERRORS]:
        loc = ".".join(str(part) for part in item["loc"]) or "(root)"
        lines.append(f"- {loc}: {item['msg']}")
    return lines


def _repair_instruction(problems: list[str]) -> str:
    return (
        "Your previous reply did not pass validation:\n"
        + "\n".join(problems)
        + "\nReturn the complete corrected JSON object only, matching the schema exactly. "
        "Keep every rule from the system instruction, including writing all prose in English."
    )


def _language_problems(issues: list[LanguageIssue]) -> list[str]:
    readable = {
        "non_latin_script": "contains non-Latin script; write it in English",
        "romanised_hindi": "is written in Hinglish; write it in natural English",
    }
    return [f"- {i.path}: {readable[i.reason]}" for i in issues[:_MAX_REPAIR_ERRORS]]


# --------------------------------------------------------------------------------------------
# Provider
# --------------------------------------------------------------------------------------------


class GeminiProvider:
    def __init__(
        self,
        *,
        client: Any,
        recorder: CallRecorder | None = None,
        timeout_s: float = 180.0,
        max_attempts: int = 4,
        max_retry_wait_s: float = 90.0,
        sleep: Sleep = asyncio.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self._client = client
        self._recorder = recorder
        self._timeout_s = timeout_s
        self._max_attempts = max_attempts
        self._max_retry_wait_s = max_retry_wait_s
        self._sleep = sleep
        self._jitter = jitter

    @classmethod
    def from_settings(
        cls, settings: Settings, *, recorder: CallRecorder | None = None
    ) -> GeminiProvider:
        if not settings.ai_configured or settings.gemini_api_key is None:
            raise AIError(AIErrorCategory.NOT_CONFIGURED)
        client = genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
            http_options=genai_types.HttpOptions(
                api_version=settings.gemini_api_version,
                timeout=int(settings.ai_request_timeout_s * 1000),
            ),
        )
        return cls(
            client=client,
            recorder=recorder,
            timeout_s=settings.ai_request_timeout_s,
            max_attempts=settings.ai_max_attempts,
            max_retry_wait_s=settings.ai_max_retry_wait_s,
        )

    # -- public API -------------------------------------------------------------------------

    async def generate_image(
        self, *, prompt: str, model: str, job_id: str | None = None
    ) -> GeneratedImage:
        """Generate one image and record metadata only; prompt and bytes are never logged."""
        started = time.perf_counter()
        attempt = 0
        failures = 0
        while True:
            attempt += 1
            call_started = time.perf_counter()
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=genai_types.GenerateContentConfig(
                            response_modalities=["IMAGE"],
                            image_config=genai_types.ImageConfig(aspect_ratio="1:1"),
                        ),
                    ),
                    timeout=self._timeout_s + 10,
                )
                problem = _response_problem(response)
                if problem is not None:
                    raise problem
                image_part = next(
                    (part for part in (response.parts or []) if part.inline_data is not None), None
                )
                if image_part is None or image_part.inline_data is None:
                    raise AIError(AIErrorCategory.INVALID_OUTPUT, detail="image missing")
                mime_type = image_part.inline_data.mime_type or ""
                data = image_part.inline_data.data
                if mime_type not in {"image/png", "image/jpeg", "image/webp"} or not data:
                    raise AIError(AIErrorCategory.INVALID_OUTPUT, detail="unsupported image format")
                await self._record_image(
                    model,
                    job_id,
                    attempt,
                    "ok",
                    _elapsed_ms(call_started),
                    usage=_usage(response),
                )
                return GeneratedImage(data, mime_type, model, _elapsed_ms(started))
            except genai_errors.APIError as exc:
                error = classify_api_error(exc, max_retry_wait_s=self._max_retry_wait_s)
            except _TIMEOUT_EXC:
                error = AIError(AIErrorCategory.TIMEOUT, detail="image request timed out")
            except _NETWORK_EXC as exc:
                error = AIError(AIErrorCategory.NETWORK, detail=type(exc).__name__)
            except AIError as exc:
                await self._record_image(
                    model, job_id, attempt, "invalid", _elapsed_ms(call_started), exc.category
                )
                raise
            await self._record_image(
                model, job_id, attempt, "error", _elapsed_ms(call_started), error.category
            )
            failures += 1
            if not error.retryable or failures >= self._max_attempts:
                raise error
            await self._sleep(self._backoff_delay(failures, error.retry_after_s))

    async def _record_image(
        self,
        model: str,
        job_id: str | None,
        attempt: int,
        status: str,
        latency_ms: int,
        category: AIErrorCategory | None = None,
        usage: TokenUsage | None = None,
    ) -> None:
        usage = usage or TokenUsage()
        logger.info(
            "ai image call",
            extra=log_fields(
                task="character_visual",
                model=model,
                prompt="character_visual_v1",
                attempt=attempt,
                status=status,
                latency_ms=latency_ms,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                thinking_tokens=usage.thinking_tokens,
                error_category=category.value if category else None,
            ),
        )
        if self._recorder is None:
            return
        try:
            await self._recorder(
                CallRecord(
                    task="character_visual",
                    model=model,
                    prompt_name="character_visual",
                    prompt_version=1,
                    attempt=attempt,
                    status=status,
                    latency_ms=latency_ms,
                    usage=usage,
                    error_category=category,
                    job_id=job_id,
                )
            )
        except Exception as exc:
            logger.error("ai telemetry write failed", extra=log_fields(exc_type=type(exc).__name__))

    async def generate_structured[T: BaseModel](
        self, request: StructuredRequest[T]
    ) -> StructuredResult[T]:
        started = time.perf_counter()
        config = genai_types.GenerateContentConfig(
            system_instruction=request.system,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=serving_schema(request.schema),
        )
        contents: list[genai_types.Content] = [
            genai_types.Content(role="user", parts=[genai_types.Part(text=request.user)])
        ]
        total_usage = TokenUsage()
        attempts = 0
        repaired = False

        for round_index in range(2):  # initial answer, then at most one repair
            response, latency_ms, attempts = await self._call_with_retries(
                request, contents, config, attempts
            )
            usage = _usage(response)
            total_usage += usage

            problem = _response_problem(response)
            if problem is not None:
                await self._record(request, attempts, "error", latency_ms, usage, problem.category)
                raise problem

            text = response.text or ""
            problems: list[str]
            try:
                value = request.schema.model_validate_json(text)
                problems = _language_problems(find_language_issues(value))
                if request.extra_checks is not None:
                    problems += request.extra_checks(value)
            except ValidationError as exc:
                problems = _validation_summary(exc)

            if not problems:
                await self._record(request, attempts, "ok", latency_ms, usage, None)
                return StructuredResult(
                    value=value,
                    model=request.model,
                    model_version=response.model_version,
                    usage=total_usage,
                    attempts=attempts,
                    repaired=repaired,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )

            await self._record(
                request, attempts, "invalid", latency_ms, usage, AIErrorCategory.INVALID_OUTPUT
            )
            logger.warning(
                "ai output failed validation",
                extra=log_fields(
                    task=request.task,
                    model=request.model,
                    problems=len(problems),
                    problem_summaries=problems,
                    problem_paths=[
                        problem.removeprefix("- ").split(":", 1)[0] for problem in problems
                    ],
                    round=round_index,
                ),
            )
            if round_index == 0:
                repaired = True
                contents = [
                    *contents,
                    genai_types.Content(role="model", parts=[genai_types.Part(text=text)]),
                    genai_types.Content(
                        role="user", parts=[genai_types.Part(text=_repair_instruction(problems))]
                    ),
                ]

        raise AIError(AIErrorCategory.INVALID_OUTPUT, detail="failed validation after repair")

    async def list_models(self) -> list[ModelInfo]:
        try:
            pager = await self._client.aio.models.list(config={"page_size": 1000})
            models: list[ModelInfo] = []
            async for m in pager:
                models.append(
                    ModelInfo(
                        id=str(m.name or "").removeprefix("models/"),
                        display_name=m.display_name,
                        supported_actions=tuple(m.supported_actions or ()),
                        input_token_limit=m.input_token_limit,
                        output_token_limit=m.output_token_limit,
                    )
                )
            return models
        except genai_errors.APIError as exc:
            raise classify_api_error(exc, max_retry_wait_s=self._max_retry_wait_s) from None
        except _TIMEOUT_EXC:
            raise AIError(AIErrorCategory.TIMEOUT) from None
        except _NETWORK_EXC as exc:
            raise AIError(AIErrorCategory.NETWORK, detail=type(exc).__name__) from None

    # -- internals --------------------------------------------------------------------------

    async def _call_with_retries[T: BaseModel](
        self,
        request: StructuredRequest[T],
        contents: list[genai_types.Content],
        config: genai_types.GenerateContentConfig,
        attempts_so_far: int,
    ) -> tuple[genai_types.GenerateContentResponse, int, int]:
        transient_failures = 0
        attempt = attempts_so_far
        while True:
            attempt += 1
            call_started = time.perf_counter()
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=request.model, contents=contents, config=config
                    ),
                    timeout=self._timeout_s + 10,  # backstop for the SDK's own timeout
                )
                return response, _elapsed_ms(call_started), attempt
            except genai_errors.APIError as exc:
                error = classify_api_error(exc, max_retry_wait_s=self._max_retry_wait_s)
            except _TIMEOUT_EXC:
                error = AIError(AIErrorCategory.TIMEOUT, detail="request timed out")
            except _NETWORK_EXC as exc:
                error = AIError(AIErrorCategory.NETWORK, detail=type(exc).__name__)

            await self._record(
                request, attempt, "error", _elapsed_ms(call_started), TokenUsage(), error.category
            )
            transient_failures += 1
            if not error.retryable or transient_failures >= self._max_attempts:
                logger.warning(
                    "ai call failed",
                    extra=log_fields(
                        task=request.task,
                        model=request.model,
                        category=error.category.value,
                        detail=error.detail,
                        attempts=attempt,
                    ),
                )
                raise error
            delay = self._backoff_delay(transient_failures, error.retry_after_s)
            logger.info(
                "ai call retrying",
                extra=log_fields(
                    task=request.task,
                    model=request.model,
                    category=error.category.value,
                    attempt=attempt,
                    delay_s=round(delay, 2),
                ),
            )
            if request.on_retry is not None:
                await request.on_retry(error, delay)
            await self._sleep(delay)

    def _backoff_delay(self, failures: int, hinted: float | None) -> float:
        if hinted is not None:
            return min(hinted, self._max_retry_wait_s) + self._jitter()
        base = min(_BACKOFF_BASE_S * 2.0 ** (failures - 1), _BACKOFF_CAP_S)
        return base * (0.5 + self._jitter() / 2)

    async def _record[T: BaseModel](
        self,
        request: StructuredRequest[T],
        attempt: int,
        status: str,
        latency_ms: int,
        usage: TokenUsage,
        category: AIErrorCategory | None,
    ) -> None:
        logger.info(
            "ai call",
            extra=log_fields(
                task=request.task,
                model=request.model,
                prompt=request.prompt_name,
                prompt_version=request.prompt_version,
                attempt=attempt,
                status=status,
                latency_ms=latency_ms,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                thinking_tokens=usage.thinking_tokens,
                error_category=category.value if category else None,
            ),
        )
        if self._recorder is None:
            return
        record = CallRecord(
            task=request.task,
            model=request.model,
            prompt_name=request.prompt_name,
            prompt_version=request.prompt_version,
            attempt=attempt,
            status=status,
            latency_ms=latency_ms,
            usage=usage,
            error_category=category,
            job_id=request.job_id,
        )
        try:
            await self._recorder(record)
        except Exception as exc:  # telemetry must never break an analysis call
            logger.error("ai telemetry write failed", extra=log_fields(exc_type=type(exc).__name__))


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
