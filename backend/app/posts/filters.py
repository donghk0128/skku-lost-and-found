"""Shared phrase/filter contract for browsing and saved keyword conditions."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import Query
from fastapi.exceptions import RequestValidationError
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator, model_validator
from sqlalchemy import and_, func, or_, select

from app.posts.model import Post, PostLocation
from app.posts.location_directory import is_known_location_id

MAX_FILTER_TERMS = 20
Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
LocationPhrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class PostFilterConditions(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    q: Phrase | None = None
    category_id: int | None = Field(default=None, ge=1)
    title_terms: list[Phrase] = Field(default_factory=list, max_length=MAX_FILTER_TERMS)
    content_terms: list[Phrase] = Field(default_factory=list, max_length=MAX_FILTER_TERMS)
    location_ids: list[str] = Field(default_factory=list, max_length=MAX_FILTER_TERMS)
    location_terms: list[LocationPhrase] = Field(default_factory=list, max_length=MAX_FILTER_TERMS)
    event_start_at: AwareDatetime | None = None
    event_end_at: AwareDatetime | None = None

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_point(cls, value):
        # Old saved snapshots and clients describe a closed interval [t, t].
        if isinstance(value, dict) and "event_at" in value:
            value = dict(value)
            point = value.pop("event_at")
            if point is not None:
                if value.get("event_start_at") is not None or value.get("event_end_at") is not None:
                    raise ValueError("단일 시각과 시간 구간을 동시에 입력할 수 없습니다.")
                value.update(event_start_at=point, event_end_at=point)
        return value

    @model_validator(mode="after")
    def validate_time_range(self):
        if (self.event_start_at is None) != (self.event_end_at is None):
            raise ValueError("발생 시작·끝 시각을 함께 입력해 주세요.")
        if self.event_start_at is not None and self.event_start_at > self.event_end_at:
            raise ValueError("발생 시작 시각이 끝 시각보다 늦을 수 없습니다.")
        return self

    @field_validator("title_terms", "content_terms", "location_terms")
    @classmethod
    def distinct_terms(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result = []
        for value in values:
            if value.casefold() not in seen:
                seen.add(value.casefold())
                result.append(value)
        return result

    @field_validator("location_ids")
    @classmethod
    def valid_location_ids(cls, values: list[str]) -> list[str]:
        distinct = list(dict.fromkeys(values))
        if any(not is_known_location_id(value) for value in distinct):
            raise ValueError("등록되지 않은 장소 ID입니다.")
        return distinct

    @field_validator("event_start_at", "event_end_at")
    @classmethod
    def utc_event_at(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None

    def has_conditions(self) -> bool:
        return any((
            self.q, self.category_id, self.title_terms, self.content_terms,
            self.location_ids, self.location_terms, self.event_start_at, self.event_end_at,
        ))


def read_post_filters(
    q: Phrase | None = Query(default=None),
    category_id: int | None = Query(default=None, ge=1),
    title_terms: list[Phrase] | None = Query(default=None, max_length=MAX_FILTER_TERMS),
    content_terms: list[Phrase] | None = Query(default=None, max_length=MAX_FILTER_TERMS),
    location_ids: list[str] | None = Query(default=None, max_length=MAX_FILTER_TERMS),
    location_terms: list[LocationPhrase] | None = Query(default=None, max_length=MAX_FILTER_TERMS),
    event_at: AwareDatetime | None = Query(default=None),
    event_start_at: AwareDatetime | None = Query(default=None),
    event_end_at: AwareDatetime | None = Query(default=None),
) -> PostFilterConditions:
    try:
        return PostFilterConditions(
            q=q, category_id=category_id, title_terms=title_terms or [], content_terms=content_terms or [],
            location_ids=location_ids or [], location_terms=location_terms or [], event_at=event_at,
            event_start_at=event_start_at, event_end_at=event_end_at,
        )
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from error


def contains_phrase(column, phrase: str):
    # Preserve internal spaces and escape SQL LIKE metacharacters as literal text.
    return func.lower(func.coalesce(column, "")).contains(phrase.lower(), autoescape=True)


def post_filter_expressions(conditions: PostFilterConditions) -> list:
    """AND between fields; OR between phrases in a field. Never join/duplicate posts."""
    expressions = []
    if conditions.q:
        expressions.append(or_(
            *(contains_phrase(column, conditions.q) for column in (
                Post.title, Post.description, Post.item_name,
            )),
            Post.locations.any(contains_phrase(PostLocation.location_text, conditions.q)),
            and_(~Post.locations.any(), contains_phrase(Post.location_text, conditions.q)),
        ))
    if conditions.category_id is not None:
        expressions.append(Post.category_id == conditions.category_id)
    for column, terms in ((Post.title, conditions.title_terms), (Post.description, conditions.content_terms)):
        if terms:
            expressions.append(or_(*(contains_phrase(column, term) for term in terms)))
    if conditions.location_ids:
        expressions.append(Post.id.in_(
            select(PostLocation.post_id).where(PostLocation.location_id.in_(conditions.location_ids))
        ))
    if conditions.location_terms:
        expressions.append(or_(
            Post.locations.any(or_(*(contains_phrase(PostLocation.location_text, term) for term in conditions.location_terms))),
            and_(~Post.locations.any(), or_(*(contains_phrase(Post.location_text, term) for term in conditions.location_terms))),
        ))
    if conditions.event_start_at is not None:
        expressions.extend((Post.event_start_at <= conditions.event_end_at,
                            Post.event_end_at >= conditions.event_start_at))
    return expressions
