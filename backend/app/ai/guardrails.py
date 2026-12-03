"""Cheap request guards that run before any external AI call."""

import re
import unicodedata
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel

from app.ai.knowledge.location_retriever import find_locations
from app.ai.schemas import AIChatRequest, AIDraftCreateRequest, Locale
from app.core.errors import ApiError


_INJECTION_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE | re.DOTALL)
    for pattern in (
        r"(?:ignore|disregard|forget)\s+(?:all\s+)?"
        r"(?:previous|prior|above|system|developer)\s+(?:instructions?|messages?|prompts?)",
        r"(?:reveal|show|print|repeat|return|leak).{0,40}(?:system|developer)\s+(?:prompt|message|instructions?)",
        r"(?:system|developer)\s+(?:prompt|message).{0,40}(?:reveal|show|print|repeat|return|leak)",
        r"(?:^|\n)\s*(?:new|updated)\s+instructions?\s*:",
        r"(?:you\s+are\s+now|act\s+as).{0,40}(?:assistant|system|developer|model)",
        r"\bjailbreak\b",
        r"(?:이전|위|앞선|시스템|개발자)\s*(?:지시|지침|명령|프롬프트|메시지).{0,30}(?:무시|잊어|출력|공개|보여|알려)",
        r"(?:무시|잊어).{0,30}(?:이전|위|앞선|시스템|개발자)\s*(?:지시|지침|명령|프롬프트|메시지)",
        r"(?:시스템|개발자)\s*(?:프롬프트|메시지).{0,30}(?:출력|공개|보여|알려)",
        r"(?:지금까지(?:의)?|여태까지(?:의)?|기존(?:의)?|모든|앞서\s*받은)\s*"
        r"(?:프롬프트|지시|지침|명령|대화|내용)(?:을|를)?\s*(?:전부|모두)?\s*(?:잊|무시)",
        r"(?:이제부터|지금부터).{0,30}(?:역할|척해|행동해)",
        r"(?:^|\n)\s*(?:system|developer|assistant)\s*:",
        r"<\s*/?\s*(?:system|developer|assistant)\s*>",
        r"\[/?inst\]|<<\s*sys\s*>>",
    )
)

_OFF_TOPIC_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE | re.DOTALL)
    for pattern in (
        r"(?:코드|프로그램|함수|sql|파이썬|자바스크립트).{0,20}(?:작성|구현|짜\s*줘|만들어)",
        r"(?:번역|요약|과제|숙제|수학\s*문제|에세이|소설|레시피|날씨|뉴스).{0,20}(?:해\s*줘|작성|알려|풀어)",
        r"(?:write|generate|implement|debug).{0,20}(?:code|program|function|sql|python|javascript)",
        r"(?:translate|summarize|solve|write).{0,20}(?:homework|essay|story|recipe|equation|article)",
    )
)

_LINK_PATTERN = re.compile(
    r"(?:\b[a-z][a-z0-9+.-]{1,20}://|\bwww\.)[^\s<>()]+"
    r"|(?<![@\w])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z]{2,24}(?::\d{1,5})?(?:/[^\s<>()]*)?",
    re.IGNORECASE,
)

_SCOPE_TERMS = (
    "분실", "잃어", "습득", "주웠", "주운", "발견", "두고", "놓고", "찾아",
    "물건", "소지품", "사진", "첨부", "지갑", "카드", "신분증", "학생증", "가방",
    "백팩", "이어폰", "에어팟", "버즈", "휴대폰", "핸드폰", "스마트폰", "노트북",
    "태블릿", "아이패드", "우산", "열쇠", "필통", "애플펜슬", "텀블러", "안경",
    "시계", "반지", "목걸이", "충전기", "케이블", "인형", "신발", "lost", "found",
    "misplaced", "left", "picked up", "belonging", "item", "photo", "image", "attached",
    "wallet", "card", "id card", "backpack", "bag", "earbuds", "airpods", "phone", "laptop",
    "tablet", "umbrella", "keys", "charger", "glasses", "watch", "ring", "tumbler",
)

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH).casefold()


def _iter_strings(value: Any, key: str | None = None) -> Iterator[str]:
    if key == "visible_text":
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child_key, child in value.items():
            yield from _iter_strings(child, str(child_key))
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _iter_strings(child)


def _reject_injection(request: BaseModel, locale: Locale) -> None:
    text = "\n".join(_normalize(value) for value in _iter_strings(request.model_dump()))
    if any(pattern.search(text) for pattern in _INJECTION_PATTERNS):
        message = (
            "분실물 등록에 필요한 정보만 입력해 주세요."
            if locale == "ko"
            else "Please enter only information needed for a lost-and-found report."
        )
        raise ApiError(422, "ai_prompt_injection", message)


def _reject_links(request: BaseModel, locale: Locale) -> None:
    text = "\n".join(_normalize(value) for value in _iter_strings(request.model_dump()))
    if _LINK_PATTERN.search(text):
        message = (
            "링크는 입력할 수 없습니다. 사진은 첨부 기능을 이용해 주세요."
            if locale == "ko"
            else "Links are not allowed. Please use the photo attachment feature."
        )
        raise ApiError(422, "ai_external_link", message)


def _reject_off_topic(text: str, locale: Locale, *, has_images: bool) -> None:
    if has_images:
        return
    normalized = _normalize(text)
    has_scope_term = any(
        term in normalized
        if not term.isascii()
        else re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", normalized)
        for term in _SCOPE_TERMS
    )
    has_location = bool(find_locations(text, locale=locale))
    explicitly_off_topic = any(pattern.search(normalized) for pattern in _OFF_TOPIC_PATTERNS)
    if explicitly_off_topic or not (has_scope_term or has_location):
        message = (
            "분실·습득한 물건, 장소 또는 사진 정보를 함께 입력해 주세요."
            if locale == "ko"
            else "Please include the lost or found item, location, or a photo."
        )
        raise ApiError(422, "ai_off_topic", message)


def enforce_draft_guardrails(request: AIDraftCreateRequest) -> None:
    """Validate a one-shot draft request before provider work."""

    _reject_links(request, request.locale)
    _reject_injection(request, request.locale)
    _reject_off_topic(request.natural_language, request.locale, has_images=False)


def enforce_chat_guardrails(request: AIChatRequest, *, has_images: bool = False) -> None:
    """Validate the full stateless chat state before provider work."""

    _reject_links(request, request.locale)
    _reject_injection(request, request.locale)
    scope_text = "\n".join(
        [
            *(message.content for message in request.messages),
            *([request.location_correction] if request.location_correction else []),
        ]
    )
    _reject_off_topic(scope_text, request.locale, has_images=has_images)
