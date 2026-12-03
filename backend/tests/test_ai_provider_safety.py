"""Operational safety limits for outbound AI provider calls."""

from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from app.ai.core.providers import HttpProvider, OpenAIProvider, ProviderError
from app.ai.core.schemas import DraftRequest, PostDraft, RequiredFields
from app.ai.core.vision_providers import HttpVisionProvider


REQUEST = DraftRequest(
    post_type="LOST",
    natural_language="Black wallet near the library",
    reference_time=datetime(2026, 12, 3, tzinfo=timezone.utc),
    locale="en",
)


class FailingTextProvider(HttpProvider):
    def __init__(self, error_kind: str):
        super().__init__("test", 1)
        self.error_kind = error_kind
        self.calls = 0

    def _generate_once(self, request):
        self.calls += 1
        raise ProviderError(self.error_kind)

    def extract_required_fields(self, request):
        return RequiredFields()


class FailingVisionProvider(HttpVisionProvider):
    def __init__(self, error_kind: str):
        super().__init__("test", 1)
        self.error_kind = error_kind
        self.calls = 0

    def _analyze_once(self, image, mime_type, locale):
        self.calls += 1
        raise ProviderError(self.error_kind)


@pytest.mark.parametrize("provider", [FailingTextProvider("rate_limited"), FailingVisionProvider("rate_limited")])
def test_rate_limit_is_not_retried(provider):
    with pytest.raises(ProviderError, match="rate_limited"):
        if isinstance(provider, FailingTextProvider):
            provider.generate(REQUEST)
        else:
            provider.analyze(b"image", "image/png", "en")

    assert provider.calls == 1


@pytest.mark.parametrize("provider", [FailingTextProvider("unavailable"), FailingVisionProvider("timeout")])
def test_transient_failure_is_retried_only_once(provider, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)

    with pytest.raises(ProviderError):
        if isinstance(provider, FailingTextProvider):
            provider.generate(REQUEST)
        else:
            provider.analyze(b"image", "image/png", "en")

    assert provider.calls == 2


def test_openai_uses_separate_output_limits_for_draft_and_extraction(monkeypatch):
    provider = OpenAIProvider(
        "test",
        "test-key",
        draft_max_output_tokens=321,
        extraction_max_output_tokens=123,
    )
    sent = []
    outputs = iter([
        PostDraft(
            title="Black wallet",
            description="Black wallet near the library.",
            item_name="wallet",
            category_code="WALLET",
        ).model_dump_json(),
        RequiredFields(item_name="wallet").model_dump_json(),
    ])

    def fake_post(url, **kwargs):
        sent.append(kwargs["json"])
        return {
            "output": [{"content": [{"type": "output_text", "text": next(outputs)}]}],
            "usage": {},
        }, 0.01

    monkeypatch.setattr(provider, "_post", fake_post)

    provider.generate(REQUEST)
    provider.extract_required_fields(REQUEST)

    assert sent[0]["max_output_tokens"] == 321
    assert sent[1]["max_output_tokens"] == 123


def test_busy_slot_fails_before_http_call(monkeypatch):
    provider = OpenAIProvider("test", "test-key")

    @contextmanager
    def busy_slot(_):
        yield False

    monkeypatch.setattr("app.ai.core.providers.outbound_ai_slot", busy_slot)
    monkeypatch.setattr("app.ai.core.providers.httpx.post", lambda *args, **kwargs: pytest.fail("HTTP called"))

    with pytest.raises(ProviderError, match="busy"):
        provider._post("https://example.invalid")
