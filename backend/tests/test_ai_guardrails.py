import pytest

from app.ai.guardrails import enforce_draft_guardrails
from app.ai.schemas import AIDraftCreateRequest
from app.core.errors import ApiError


def test_draft_guardrail_allows_unknown_items_but_rejects_explicitly_off_topic_text():
    enforce_draft_guardrails(AIDraftCreateRequest(
        post_type="LOST",
        locale="en",
        natural_language="yesterday, HSSC student hall, airpod",
    ))

    with pytest.raises(ApiError) as error:
        enforce_draft_guardrails(AIDraftCreateRequest(
            post_type="LOST",
            locale="en",
            natural_language="write Python code",
        ))
    assert error.value.code == "ai_off_topic"
