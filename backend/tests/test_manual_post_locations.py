"""Manual location requirements must not change the AI-assisted contract."""

from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_posts_api import api_client, create_author, post_payload
from app.core.security import create_access_token
from app.posts.model import Post


def authorized(engine):
    return {"Authorization": f"Bearer {create_access_token(create_author(engine))}"}


@pytest.mark.parametrize("fields", [
    {},
    {"locations": []},
    {"locations": [{"location_text": "도서관 앞"}]},
    {"locations": [{"latitude": 37.3, "longitude": 127}]},
    {"locations": [{"location_id": "nsc_samsung_library"}, {"location_text": "앞문"}]},
    {"location_text": "도서관 앞", "latitude": 37.3, "longitude": 127},
])
def test_manual_create_requires_an_id_for_every_location(api_client, fields):
    client, engine = api_client
    response = client.post(
        "/api/v1/posts", headers=authorized(engine),
        json={**post_payload(with_location=False), **fields},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "location_required"
    with Session(engine) as db:
        assert db.scalars(select(Post)).all() == []


@pytest.mark.parametrize("detail,display", [(None, "삼성학술정보관"), ("1층", "삼성학술정보관 1층")])
def test_manual_create_stores_selected_id_and_optional_detail(api_client, detail, display):
    client, engine = api_client
    response = client.post(
        "/api/v1/posts", headers=authorized(engine),
        json={**post_payload(), "locations": [{
            "location_id": "nsc_samsung_library", "location_text": detail,
        }]},
    )
    assert response.status_code == 201, response.text
    post = response.json()
    assert post["location_text"] == display
    assert post["locations"][0]["location_id"] == "nsc_samsung_library"
    assert post["locations"][0]["location_text"] == detail
    assert post["locations"][0]["display_text_en"] == (
        "Samsung Library" if detail is None else f"Samsung Library {detail}"
    )
    assert client.get(f"/api/v1/posts/{post['id']}").json() == post


def test_manual_location_updates_preserve_id_and_reject_clearing_without_data_loss(api_client):
    client, engine = api_client
    headers = authorized(engine)
    created = client.post("/api/v1/posts", headers=headers, json=post_payload()).json()
    path = f"/api/v1/posts/{created['id']}"
    for locations in ([], [{"location_text": "임의 장소"}], [{"latitude": 0, "longitude": 0}]):
        response = client.patch(path, headers=headers, json={"title": "저장되면 안 됨", "locations": locations})
        assert response.status_code == 422
        assert client.get(path).json() == created
    updated = client.patch(path, headers=headers, json={"location_text": "1층"})
    assert updated.status_code == 200
    assert updated.json()["locations"][0]["location_id"] == "nsc_student_center"
    assert updated.json()["location_text"] == "자과캠 학생회관 1층"
    assert updated.json()["locations"][0]["display_text_en"] == "NSC Student Center 1층"
    cleared_detail = client.patch(path, headers=headers, json={"location_text": None})
    assert cleared_detail.status_code == 200
    assert cleared_detail.json()["locations"][0]["location_id"] == "nsc_student_center"
    assert cleared_detail.json()["location_text"] == "자과캠 학생회관"


@pytest.mark.parametrize("fields", [{}, {"locations": []}, {"location_text": "도서관 앞"}, {
    "locations": [{"location_text": "도서관 앞"}, {"latitude": 0, "longitude": 0}],
}])
def test_ai_assisted_create_and_edit_keep_optional_locations(api_client, fields):
    client, engine = api_client
    headers = authorized(engine)
    created = client.post(
        "/api/v1/posts/ai-assisted", headers=headers,
        json={**post_payload(with_location=False), **fields},
    )
    assert created.status_code == 201, created.text
    post = created.json()
    assert post["creation_method"] == "AI_ASSISTED"
    edited = client.patch(f"/api/v1/posts/{post['id']}", headers=headers, json={"locations": []})
    assert edited.status_code == 200
    assert edited.json()["locations"] == []


def test_legacy_manual_post_can_be_read_and_edited_without_inventing_an_id(api_client):
    client, engine = api_client
    headers = authorized(engine)
    created = client.post(
        "/api/v1/posts/ai-assisted", headers=headers,
        json={**post_payload(with_location=False), "location_text": "학생회관"},
    ).json()
    # Represent an existing manual post written before canonical IDs were stored.
    with Session(engine) as db:
        db.get(Post, UUID(created["id"])).creation_method = "MANUAL"
        db.commit()
    path = f"/api/v1/posts/{created['id']}"
    assert client.get(path).json()["locations"][0]["location_id"] is None
    edited = client.patch(path, headers=headers, json={"title": "수정한 제목"})
    assert edited.status_code == 200
    assert edited.json()["locations"][0]["location_id"] is None
    assert client.patch(path, headers=headers, json={"location_text": "다른 곳"}).status_code == 422
    filtered = client.get("/api/v1/posts", params={"location_ids": "nsc_student_center"})
    assert filtered.json()["total"] == 0
    selected = client.patch(path, headers=headers, json={"locations": [{"location_id": "nsc_student_center"}]})
    assert selected.status_code == 200
    assert client.get("/api/v1/posts", params={"location_ids": "nsc_student_center"}).json()["total"] == 1
