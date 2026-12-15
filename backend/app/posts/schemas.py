"""Request and response shapes for post endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from app.posts.constants import MAX_POST_LOCATIONS
from app.posts.location_directory import is_known_location_id, location_display_text


PostType = Literal["LOST", "FOUND"]
PostStatus = Literal["OPEN", "COMPLETED"]
CreationMethod = Literal["MANUAL", "AI_ASSISTED"]


def validate_location_and_time(
    latitude: Decimal | None,
    longitude: Decimal | None,
    event_start_at: datetime | None,
    event_end_at: datetime | None,
) -> None:
    if (latitude is None) != (longitude is None):
        raise PydanticCustomError("coordinates_pair", "위도와 경도를 함께 입력해 주세요.")
    if (event_start_at is None) != (event_end_at is None):
        raise PydanticCustomError("event_time_pair", "발생 시작·끝 시각을 함께 입력해 주세요.")
    if event_start_at is not None and event_end_at is not None and event_start_at > event_end_at:
        raise PydanticCustomError("event_time_order", "발생 시작 시각이 끝 시각보다 늦을 수 없습니다.")


class PostLocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    location_id: str | None = Field(default=None, min_length=1, max_length=100)
    location_text: str | None = Field(default=None, min_length=1, max_length=255)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=9, decimal_places=6)

    @model_validator(mode="after")
    def validate_location(self) -> Self:
        validate_location_and_time(self.latitude, self.longitude, None, None)
        if self.location_id is not None and not is_known_location_id(self.location_id):
            raise PydanticCustomError("location_id_unknown", "등록되지 않은 장소 ID입니다.")
        if self.location_id is None and self.location_text is None and self.latitude is None:
            raise PydanticCustomError("location_empty", "장소 ID, 설명 또는 좌표를 입력해 주세요.")
        return self


def validate_location_input(fields: set[str]) -> None:
    if "locations" in fields and fields & {"location_text", "latitude", "longitude"}:
        raise PydanticCustomError(
            "location_input_conflict", "locations와 기존 단일 장소 필드를 동시에 입력할 수 없습니다.",
        )


class PostCreateFields(BaseModel):
    """Legacy post fields also used by the unchanged AI draft contract."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    post_type: PostType
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1)
    item_name: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    location_text: str | None = Field(default=None, min_length=1, max_length=255)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=9, decimal_places=6)
    event_start_at: AwareDatetime | None = None
    event_end_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_details(self) -> Self:
        validate_location_and_time(
            self.latitude,
            self.longitude,
            self.event_start_at,
            self.event_end_at,
        )
        return self


class PostCreateRequest(PostCreateFields):
    locations: list[PostLocationRequest] = Field(default_factory=list, max_length=MAX_POST_LOCATIONS)

    @model_validator(mode="after")
    def validate_location_source(self) -> Self:
        validate_location_input(self.model_fields_set)
        return self


class PostUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, min_length=1)
    item_name: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    location_text: str | None = Field(default=None, min_length=1, max_length=255)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=9, decimal_places=6)
    locations: list[PostLocationRequest] = Field(default_factory=list, max_length=MAX_POST_LOCATIONS)
    event_start_at: AwareDatetime | None = None
    event_end_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        validate_location_input(self.model_fields_set)
        if not self.model_fields_set:
            raise PydanticCustomError("post_update_empty", "수정할 필드를 하나 이상 입력해 주세요.")
        if any(getattr(self, field) is None for field in {"title", "description"} & self.model_fields_set):
            raise PydanticCustomError("post_update_null", "제목과 설명에 null을 사용할 수 없습니다.")
        for first, second in (("latitude", "longitude"), ("event_start_at", "event_end_at")):
            if (first in self.model_fields_set) != (second in self.model_fields_set):
                raise PydanticCustomError("post_update_pair", f"{first}와 {second}를 함께 수정해 주세요.")
        validate_location_and_time(
            self.latitude,
            self.longitude,
            self.event_start_at,
            self.event_end_at,
        )
        return self


class PostStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["COMPLETED"]


class PostLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    location_id: str | None
    location_text: str | None
    display_text: str | None = None
    display_text_en: str | None = None
    latitude: float | None
    longitude: float | None

    @model_validator(mode="after")
    def build_display_text(self) -> Self:
        self.display_text = location_display_text(self.location_id, self.location_text)
        self.display_text_en = location_display_text(self.location_id, self.location_text, "en")
        return self


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author_id: UUID
    author_nickname: str
    post_type: PostType
    title: str
    description: str
    item_name: str | None
    category_id: int | None
    location_text: str | None
    latitude: float | None
    longitude: float | None
    locations: list[PostLocationResponse]
    event_start_at: datetime | None
    event_end_at: datetime | None
    status: PostStatus
    creation_method: CreationMethod
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def display_primary_location(self) -> Self:
        if self.locations:
            primary = self.locations[0]
            self.location_text = primary.display_text
        return self


class PostListResponse(BaseModel):
    items: list[PostResponse]
    total: int
    limit: int
    offset: int


class PostLimitsResponse(BaseModel):
    max_locations: int


class LocationOptionResponse(BaseModel):
    id: str
    campus: str | None
    building_number: str | None
    name: str
    aliases: list[str]


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class PostImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_id: UUID
    content_type: str
    position: int
    created_at: datetime
    content_url: str
