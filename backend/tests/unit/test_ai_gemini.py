from __future__ import annotations

import asyncio
import json
import logging

import httpx
import pytest
from google.genai import types as genai_types
from pydantic import BaseModel, ConfigDict, Field

from app.ai.errors import AIError, AIErrorCategory
from app.ai.gemini import GeminiProvider
from app.ai.language import Verbatim
from app.ai.schema import serving_schema
from app.ai.types import CallRecord, StructuredRequest
from app.core.config import Settings
from tests.doubles.fake_genai import FakeGenaiClient, api_error, rate_limited, response


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    quote: Verbatim
    message_ids: list[str] = Field(min_length=1)


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str
    findings: list[Finding]


GOOD = json.dumps(
    {
        "summary": "The group plans a weekend trek and argues about the start time.",
        "findings": [
            {"title": "Early planner", "quote": "subah 6 baje nikalenge", "message_ids": ["m1"]}
        ],
    }
)


def request(**overrides: object) -> StructuredRequest[Report]:
    values: dict[str, object] = {
        "task": "unit_test",
        "prompt_name": "unit",
        "prompt_version": 1,
        "system": "system",
        "user": "<chat_data>...</chat_data>",
        "schema": Report,
        "model": "gemini-test",
    }
    values.update(overrides)
    return StructuredRequest(**values)  # type: ignore[arg-type]


class Harness:
    def __init__(self, outcomes: list[object], **kwargs: object) -> None:
        self.client = FakeGenaiClient(outcomes)
        self.records: list[CallRecord] = []
        self.sleeps: list[float] = []

        async def record(r: CallRecord) -> None:
            self.records.append(r)

        async def sleep(seconds: float) -> None:
            self.sleeps.append(seconds)

        self.provider = GeminiProvider(
            client=self.client,
            recorder=record,
            sleep=sleep,
            jitter=lambda: 0.0,
            **kwargs,  # type: ignore[arg-type]
        )

    def run(self, req: StructuredRequest[Report] | None = None):  # type: ignore[no-untyped-def]
        return asyncio.run(self.provider.generate_structured(req or request()))


def test_success_validates_and_records_usage() -> None:
    h = Harness([response(GOOD)])
    result = h.run()
    assert result.value.findings[0].message_ids == ["m1"]
    assert (result.attempts, result.repaired) == (1, False)
    assert result.usage.input_tokens == 100 and result.usage.thinking_tokens == 5
    assert [(r.status, r.attempt, r.error_category) for r in h.records] == [("ok", 1, None)]
    config = h.client.calls[0]["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == serving_schema(Report)
    assert config.system_instruction == "system"


def test_invalid_json_gets_one_repair_with_field_errors_only() -> None:
    bad = json.dumps({"summary": "secret chat words here", "findings": [{"title": "x"}]})
    h = Harness([response(bad), response(GOOD)])
    result = h.run()
    assert (result.attempts, result.repaired) == (2, True)
    assert result.usage.input_tokens == 200
    repair_turn = h.client.calls[1]["contents"][-1].parts[0].text
    assert "findings.0.quote: Field required" in repair_turn
    assert "secret chat words" not in repair_turn  # inputs are never echoed into errors
    assert [r.status for r in h.records] == ["invalid", "ok"]


class Bounded(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[str] = Field(max_length=2)
    label: str = Field(max_length=10, pattern=r"^[a-z ]+$")


def test_length_limits_are_left_out_of_the_served_schema_only() -> None:
    sent = json.dumps(serving_schema(Bounded))
    assert "maxItems" not in sent and "maxLength" not in sent
    assert "pattern" in sent  # other constraints still reach Gemini


def test_length_limits_are_still_enforced_on_the_response() -> None:
    too_many = json.dumps({"ids": ["a", "b", "c"], "label": "ok"})
    fixed = json.dumps({"ids": ["a"], "label": "ok"})
    h = Harness([response(too_many), response(fixed)])
    result = asyncio.run(h.provider.generate_structured(request(schema=Bounded)))  # type: ignore[arg-type]
    assert result.repaired is True and result.value.ids == ["a"]
    repair_turn = h.client.calls[1]["contents"][-1].parts[0].text
    assert "ids" in repair_turn and "at most 2" in repair_turn

    h = Harness([response(too_many), response(too_many)])
    with pytest.raises(AIError) as exc:
        asyncio.run(h.provider.generate_structured(request(schema=Bounded)))  # type: ignore[arg-type]
    assert exc.value.category is AIErrorCategory.INVALID_OUTPUT


def test_fails_clearly_after_one_failed_repair() -> None:
    h = Harness([response("not json"), response("{}")])
    with pytest.raises(AIError) as exc:
        h.run()
    assert exc.value.category is AIErrorCategory.INVALID_OUTPUT
    assert [r.status for r in h.records] == ["invalid", "invalid"]


def test_hindi_prose_triggers_repair_but_verbatim_quotes_are_allowed() -> None:
    hindi = json.dumps(
        {
            "summary": "ग्रुप ट्रेक की योजना बना रहा है",
            "findings": [
                {"title": "Planner", "quote": "मैं sandwiches ले आऊँगी", "message_ids": ["m2"]}
            ],
        }
    )
    hinglish = json.dumps(
        {
            "summary": "yaar sab log kal trek pe ja rahe hai aur bahut maza aayega bhai",
            "findings": [{"title": "Planner", "quote": "x", "message_ids": ["m2"]}],
        }
    )
    h = Harness([response(hindi), response(GOOD)])
    assert h.run().repaired
    repair = h.client.calls[1]["contents"][-1].parts[0].text
    assert "summary: contains non-Latin script" in repair
    assert "quote" not in repair

    h2 = Harness([response(hinglish), response(GOOD)])
    assert h2.run().repaired
    assert "written in Hinglish" in h2.client.calls[1]["contents"][-1].parts[0].text


def test_extra_checks_feed_the_repair_loop() -> None:
    def checks(report: Report) -> list[str]:
        ids = [i for f in report.findings for i in f.message_ids]
        return [f"- unknown ids: {i}" for i in ids if i != "m7"]

    fixed = GOOD.replace('"m1"', '"m7"')
    h = Harness([response(GOOD), response(fixed)])
    result = h.run(request(extra_checks=checks))
    assert result.value.findings[0].message_ids == ["m7"]
    assert "unknown ids: m1" in h.client.calls[1]["contents"][-1].parts[0].text


def test_transient_errors_retry_with_backoff_then_succeed() -> None:
    h = Harness([api_error(503, "UNAVAILABLE"), httpx.ConnectError("boom"), response(GOOD)])
    result = h.run()
    assert result.attempts == 3
    assert h.sleeps == [1.0, 2.0]  # base 2s * 2^(n-1), jitter fixed at 0 -> factor 0.5
    assert [(r.status, r.error_category) for r in h.records] == [
        ("error", AIErrorCategory.SERVER),
        ("error", AIErrorCategory.NETWORK),
        ("ok", None),
    ]


def test_rate_limit_honours_server_retry_delay() -> None:
    h = Harness([rate_limited("7s"), response(GOOD)])
    h.run()
    assert h.sleeps == [7.0]


def test_daily_quota_and_long_waits_are_not_retried() -> None:
    h = Harness([rate_limited("10861s", daily=True)])
    with pytest.raises(AIError) as exc:
        h.run()
    assert exc.value.category is AIErrorCategory.QUOTA_EXHAUSTED
    assert h.sleeps == []

    h2 = Harness([rate_limited("600s")], max_retry_wait_s=90)
    with pytest.raises(AIError) as exc2:
        h2.run()
    assert exc2.value.category is AIErrorCategory.QUOTA_EXHAUSTED


def test_retries_stop_at_max_attempts() -> None:
    h = Harness([api_error(500, "INTERNAL")] * 3, max_attempts=3)
    with pytest.raises(AIError) as exc:
        h.run()
    assert exc.value.category is AIErrorCategory.SERVER
    assert len(h.records) == 3 and len(h.sleeps) == 2


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (
            api_error(
                400,
                "INVALID_ARGUMENT",
                [{"reason": "API_KEY_INVALID"}],
                "API key not valid. Please pass a valid API key.",
            ),
            AIErrorCategory.AUTH,
        ),
        (api_error(403, "PERMISSION_DENIED"), AIErrorCategory.AUTH),
        (api_error(404, "NOT_FOUND"), AIErrorCategory.MODEL_UNAVAILABLE),
        (api_error(400, "INVALID_ARGUMENT"), AIErrorCategory.BAD_REQUEST),
    ],
)
def test_non_retryable_errors(error: Exception, category: AIErrorCategory) -> None:
    h = Harness([error])
    with pytest.raises(AIError) as exc:
        h.run()
    assert exc.value.category is category
    assert h.sleeps == []


def test_timeouts_are_retried_then_reported() -> None:
    h = Harness([httpx.ReadTimeout("slow"), TimeoutError()], max_attempts=2)
    with pytest.raises(AIError) as exc:
        h.run()
    assert exc.value.category is AIErrorCategory.TIMEOUT


def test_safety_blocks_and_truncation_fail_without_repair() -> None:
    for outcome, category in [
        (response("", block_reason="SAFETY"), AIErrorCategory.SAFETY_BLOCKED),
        (response(GOOD, finish="PROHIBITED_CONTENT"), AIErrorCategory.SAFETY_BLOCKED),
        (response('{"summary": "cut', finish="MAX_TOKENS"), AIErrorCategory.INVALID_OUTPUT),
    ]:
        h = Harness([outcome])
        with pytest.raises(AIError) as exc:
            h.run()
        assert exc.value.category is category
        assert len(h.client.calls) == 1


def test_recorder_failure_does_not_break_the_call() -> None:
    async def broken(_: CallRecord) -> None:
        raise RuntimeError("db down")

    provider = GeminiProvider(client=FakeGenaiClient([response(GOOD)]), recorder=broken)
    result = asyncio.run(provider.generate_structured(request()))
    assert result.value.summary


def test_logs_never_contain_content_or_key(caplog: pytest.LogCaptureFixture) -> None:
    secret_text = "Riya's private plan"
    bad = json.dumps({"summary": secret_text, "findings": []}) + "trailing"
    h = Harness([api_error(503, "UNAVAILABLE"), response(bad), response(bad)])
    with caplog.at_level(logging.DEBUG, logger="app.ai"), pytest.raises(AIError):
        h.run(request(user=f"<chat_data>{secret_text}</chat_data>"))
    logged = " ".join(f"{r.getMessage()} {getattr(r, 'fields', '')}" for r in caplog.records)
    assert "ai call" in logged
    assert secret_text not in logged and "Riya" not in logged


def test_from_settings_requires_a_key(make_settings) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(AIError) as exc:
        GeminiProvider.from_settings(make_settings())
    assert exc.value.category is AIErrorCategory.NOT_CONFIGURED


def test_list_models_maps_metadata() -> None:
    client = FakeGenaiClient()
    client.aio.models.listed = [
        genai_types.Model(
            name="models/gemini-test",
            supported_actions=["generateContent"],
            input_token_limit=1000,
        )
    ]
    models = asyncio.run(GeminiProvider(client=client).list_models())
    assert models[0].id == "gemini-test"
    assert models[0].supported_actions == ("generateContent",)


def test_settings_repr_hides_key(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings: Settings = make_settings(gemini_api_key="AIza-super-secret-value")
    assert "super-secret" not in repr(settings)
    assert "super-secret" not in str(settings.model_dump())
