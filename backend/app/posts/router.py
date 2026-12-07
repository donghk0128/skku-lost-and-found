"""HTTP endpoints for posts."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.service import get_current_user
from app.core.database import get_db
from app.matching.repository import MatchingRepository
from app.posts.constants import MAX_POST_LOCATIONS
from app.posts.filters import PostFilterConditions, read_post_filters
from app.posts.location_directory import campus_locations
from app.posts.model import Category, Post, PostImage
from app.posts.schemas import CategoryResponse, LocationOptionResponse, PostCreateRequest, PostImageResponse, PostLimitsResponse, PostListResponse, PostResponse, PostStatus, PostStatusUpdateRequest, PostType, PostUpdateRequest
from app.posts.service import PostService
from app.users.model import User
from app.events.service import record_business_event


router = APIRouter(prefix="/posts", tags=["posts"])
categories_router = APIRouter(prefix="/categories", tags=["categories"])


@categories_router.get("", response_model=list[CategoryResponse])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return PostService.list_categories(db)


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    request: PostCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Post:
    post = PostService.create(db, request, current_user)
    record_business_event(db, current_user.id, "post_created", post.id, post_id=post.id, properties={"creation_method": "MANUAL"})
    return post


@router.post("/ai-assisted", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_ai_assisted_post(
    request: PostCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Post:
    """Persist a user-confirmed post that began as an AI draft."""

    post = PostService.create(db, request, current_user, creation_method="AI_ASSISTED")
    record_business_event(db, current_user.id, "post_created", post.id, post_id=post.id, properties={"creation_method": "AI_ASSISTED"})
    return post


@router.get("", response_model=PostListResponse)
def list_posts(
    post_type: PostType | None = None,
    status: PostStatus | None = None,
    conditions: PostFilterConditions = Depends(read_post_filters),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PostListResponse:
    posts, total = PostService.list_visible(db, post_type, conditions.category_id, status, conditions.q, limit, offset, conditions)
    return PostListResponse(items=posts, total=total, limit=limit, offset=offset)


@router.get("/mine", response_model=PostListResponse)
def list_my_open_posts(
    post_type: PostType,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PostListResponse:
    posts = MatchingRepository.list_owned_open(db, current_user.id, post_type)
    return PostListResponse(items=posts[offset : offset + limit], total=len(posts), limit=limit, offset=offset)


@router.get("/limits", response_model=PostLimitsResponse)
def get_post_limits() -> PostLimitsResponse:
    return PostLimitsResponse(max_locations=MAX_POST_LOCATIONS)


@router.get("/location-options", response_model=list[LocationOptionResponse])
def list_location_options(
    response: Response,
    locale: Literal["ko", "en"] = "ko",
) -> list[LocationOptionResponse]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return [
        LocationOptionResponse(
            id=location.location_id,
            campus=location.campus,
            building_number=location.building_number,
            name=location.display_name(locale),
            aliases=list(location.search_names(locale)),
        )
        for location in campus_locations()
        if location.location_id is not None
    ]


@router.get("/{post_id}", response_model=PostResponse)
def get_post(post_id: UUID, db: Session = Depends(get_db)) -> Post:
    return PostService.get_visible_by_id(db, post_id)


@router.patch("/{post_id}", response_model=PostResponse)
def update_post(
    post_id: UUID,
    request: PostUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Post:
    return PostService.update(db, post_id, request, current_user)


@router.patch("/{post_id}/status", response_model=PostResponse)
def complete_post(
    post_id: UUID,
    request: PostStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Post:
    was_completed = db.scalar(select(Post.status).where(Post.id == post_id)) == "COMPLETED"
    post = PostService.complete(db, post_id, current_user)
    if not was_completed:
        record_business_event(db, current_user.id, "post_completed", post_id, post_id=post_id, properties={"completion_method": "DIRECT"})
    return post


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    PostService.delete(db, post_id, current_user)


def image_response(image: PostImage) -> PostImageResponse:
    return PostImageResponse(
        id=image.id,
        post_id=image.post_id,
        content_type=image.content_type,
        position=image.position,
        created_at=image.created_at,
        content_url=f"/api/v1/posts/{image.post_id}/images/{image.id}/content",
    )


@router.post("/{post_id}/images", response_model=PostImageResponse, status_code=status.HTTP_201_CREATED)
def upload_post_image(
    post_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PostImageResponse:
    content = file.file.read(PostService.MAX_IMAGE_BYTES + 1)
    image = PostService.upload_image(db, post_id, current_user, content, file.content_type or "")
    return image_response(image)


@router.get("/{post_id}/images", response_model=list[PostImageResponse])
def list_post_images(post_id: UUID, db: Session = Depends(get_db)) -> list[PostImageResponse]:
    return [image_response(image) for image in PostService.list_images(db, post_id)]


@router.get("/{post_id}/images/{image_id}/content")
def get_post_image_content(post_id: UUID, image_id: UUID, db: Session = Depends(get_db)) -> Response:
    content, content_type = PostService.get_image_content(db, post_id, image_id)
    return Response(content=content, media_type=content_type)
