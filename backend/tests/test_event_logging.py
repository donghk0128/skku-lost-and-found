"""Event idempotency, privacy contract, and confirmed return labels."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_posts_api import api_client, create_author  # noqa: F401
from app.core.security import create_access_token
from app.chat.model import ReturnPair
from app.events.model import EventLog
from app.users.model import User
from app.users.withdrawal import WithdrawalService


def headers(user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def test_event_retry_keeps_one_row_and_rejects_free_text(api_client):
    client, engine = api_client
    user_id = create_author(engine, "events@skku.edu")
    event_id = uuid4()
    body = {
        "event_id": str(event_id), "event_type": "screen_view", "screen": "home",
        "visit_id": str(uuid4()), "occurred_at": datetime.now(timezone.utc).isoformat(),
    }
    assert client.post("/api/v1/events", json=body).status_code == 401
    first = client.post("/api/v1/events", headers=headers(user_id), json=body)
    assert first.status_code == 202 and first.json()["accepted"] is True
    repeat = client.post("/api/v1/events", headers=headers(user_id), json=body)
    assert repeat.status_code == 202 and repeat.json()["accepted"] is False
    assert client.post("/api/v1/events", headers=headers(user_id), json={**body, "query": "010-1234-5678"}).status_code == 422
    with Session(engine) as db:
        row = db.get(EventLog, event_id)
        assert row.user_id == user_id and row.received_at is not None
        assert row.properties == {"screen": "home"}
        assert len(list(db.scalars(select(EventLog)))) == 1


def test_return_pair_requires_other_participant_confirmation(api_client):
    client, engine = api_client
    owner = create_author(engine, "pair-owner@skku.edu")
    requester = create_author(engine, "pair-requester@skku.edu")
    primary = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "LOST", "title": "분실한 지갑", "description": "검은색",
    }).json()["id"]
    counterpart = client.post("/api/v1/posts", headers=headers(requester), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "습득한 지갑", "description": "검은색",
    }).json()["id"]
    room = client.post("/api/v1/chat/rooms", headers=headers(requester), json={"post_id": primary}).json()["id"]
    base = f"/api/v1/chat/rooms/{room}"
    candidates = client.get(base + "/pair-candidates", headers=headers(requester)).json()
    assert [row["id"] for row in candidates] == [counterpart]
    proposed = client.post(base + "/return-pair", headers=headers(requester), json={"counterpart_post_id": counterpart})
    assert proposed.status_code == 200 and proposed.json()["return_pair"]["status"] == "PENDING"
    assert proposed.json()["return_pair"]["counterpart_post_title"] == "습득한 지갑"
    assert client.get(f"/api/v1/posts/{primary}").json()["status"] == "OPEN"
    assert client.post(base + "/return-pair/confirm", headers=headers(requester), json={}).status_code == 403
    confirmed = client.post(base + "/return-pair/confirm", headers=headers(owner), json={})
    assert confirmed.status_code == 200 and confirmed.json()["return_pair"]["status"] == "CONFIRMED"
    assert confirmed.json()["status"] == "ACTIVE" and confirmed.json()["close_reason"] is None
    assert confirmed.json()["return_pair"]["counterpart_post_id"] == counterpart
    notices = client.get(base + "/messages", headers=headers(requester)).json()["items"]
    assert [item["content"] for item in notices] == [
        "RETURN_REQUESTED", "RETURN_APPROVAL_SENT", "RETURN_APPROVED",
    ]
    assert notices[0]["sender_id"] == str(requester)
    assert (notices[0]["linked_post_id"], notices[0]["linked_post_title"]) == (counterpart, "습득한 지갑")
    assert notices[1]["sender_id"] == str(owner) and notices[1]["linked_post_id"] is None
    for post_id in (primary, counterpart):
        assert client.get(f"/api/v1/posts/{post_id}").json()["status"] == "COMPLETED"
    with Session(engine) as db:
        pair = db.scalar(select(ReturnPair).where(ReturnPair.room_id == UUID(room)))
        assert pair.status == "CONFIRMED"
        assert (str(pair.lost_post_id), str(pair.found_post_id)) == (primary, counterpart)
        assert db.scalar(select(EventLog).where(EventLog.event_type == "match_confirmed")) is not None


@pytest.mark.parametrize("select_second_post", [False, True])
def test_owner_can_request_return_and_requester_may_link_own_post_on_approval(api_client, select_second_post):
    client, engine = api_client
    owner = create_author(engine, f"owner-first-{select_second_post}@skku.edu")
    requester = create_author(engine, f"requester-confirm-{select_second_post}@skku.edu")
    primary = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "LOST", "title": "분실한 지갑", "description": "검은색",
    }).json()["id"]
    second = client.post("/api/v1/posts", headers=headers(requester), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "습득한 지갑", "description": "검은색",
    }).json()["id"]
    room = client.post("/api/v1/chat/rooms", headers=headers(requester), json={"post_id": primary}).json()["id"]
    base = f"/api/v1/chat/rooms/{room}"
    assert client.get(base + "/pair-candidates", headers=headers(owner)).json() == []
    assert client.post(base + "/return-pair", headers=headers(owner),
                       json={"counterpart_post_id": second}).status_code == 422
    proposed = client.post(base + "/return-pair", headers=headers(owner), json={})
    assert proposed.status_code == 200 and proposed.json()["return_pair"]["counterpart_post_id"] is None
    assert client.get(f"/api/v1/posts/{primary}").json()["status"] == "OPEN"
    assert client.post(base + "/return-pair/confirm", headers=headers(owner), json={}).status_code == 403
    body = {"counterpart_post_id": second} if select_second_post else {}
    confirmed = client.post(base + "/return-pair/confirm", headers=headers(requester), json=body)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "ACTIVE" and confirmed.json()["post_status"] == "COMPLETED"
    assert confirmed.json()["return_pair"]["counterpart_post_id"] == (second if select_second_post else None)
    notices = client.get(base + "/messages", headers=headers(owner)).json()["items"]
    assert [item["content"] for item in notices] == [
        "RETURN_REQUESTED", "RETURN_APPROVAL_SENT", "RETURN_APPROVED",
    ]
    assert notices[0]["sender_id"] == str(owner) and notices[0]["linked_post_id"] is None
    assert notices[1]["sender_id"] == str(requester)
    assert (notices[1]["linked_post_id"], notices[1]["linked_post_title"]) == (
        (second, "습득한 지갑") if select_second_post else (None, None)
    )
    assert client.get(f"/api/v1/posts/{second}").json()["status"] == ("COMPLETED" if select_second_post else "OPEN")
    assert client.post(base + "/messages", headers=headers(owner), json={"content": "고마워요"}).status_code == 201
    with Session(engine) as db:
        match = db.scalar(select(EventLog).where(EventLog.event_type == "match_confirmed"))
        assert (match is not None) == select_second_post


def test_direct_post_completion_cancels_pending_request_without_closing_chat(api_client):
    client, engine = api_client
    owner = create_author(engine, "external-complete-owner@skku.edu")
    requester = create_author(engine, "external-complete-requester@skku.edu")
    post = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "LOST", "title": "분실물", "description": "설명",
    }).json()["id"]
    room = client.post("/api/v1/chat/rooms", headers=headers(requester), json={"post_id": post}).json()["id"]
    base = f"/api/v1/chat/rooms/{room}"
    assert client.post(base + "/return-pair", headers=headers(requester), json={}).status_code == 200
    assert client.patch(f"/api/v1/posts/{post}/status", headers=headers(owner), json={"status": "COMPLETED"}).status_code == 200
    detail = client.get(base, headers=headers(requester)).json()
    assert detail["status"] == "ACTIVE" and detail["post_status"] == "COMPLETED" and detail["return_pair"] is None
    assert client.post(base + "/return-pair", headers=headers(requester), json={}).status_code == 409
    assert client.post(base + "/messages", headers=headers(requester), json={"content": "계속 대화"}).status_code == 201


def test_direct_completion_does_not_create_pair(api_client):
    client, engine = api_client
    owner = create_author(engine, "direct-owner@skku.edu")
    post = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "습득물", "description": "지갑",
    }).json()["id"]
    result = client.patch(f"/api/v1/posts/{post}/status", headers=headers(owner), json={"status": "COMPLETED"})
    assert result.status_code == 200
    with Session(engine) as db:
        assert db.scalar(select(ReturnPair)) is None
        assert db.scalar(select(EventLog).where(EventLog.event_type == "post_completed")) is not None


def test_returned_post_is_not_later_labeled_direct_completion(api_client):
    client, engine = api_client
    owner = create_author(engine, "return-owner@skku.edu")
    requester = create_author(engine, "return-requester@skku.edu")
    post = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "반환할 물건", "description": "설명",
    }).json()["id"]
    room = client.post("/api/v1/chat/rooms", headers=headers(requester), json={"post_id": post}).json()["id"]
    base = f"/api/v1/chat/rooms/{room}/return-pair"
    assert client.post(base, headers=headers(owner), json={}).status_code == 200
    assert client.post(base + "/confirm", headers=headers(requester), json={}).status_code == 200
    assert client.patch(f"/api/v1/posts/{post}/status", headers=headers(owner),
                        json={"status": "COMPLETED"}).status_code == 200
    with Session(engine) as db:
        assert db.scalar(select(EventLog).where(EventLog.event_type == "return_completed")) is not None
        assert db.scalar(select(EventLog).where(EventLog.event_type == "post_completed")) is None


def test_recommendation_event_checks_run_candidate_and_rank(api_client):
    client, engine = api_client
    owner = create_author(engine, "rank-owner@skku.edu")
    finder = create_author(engine, "rank-finder@skku.edu")
    source = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "LOST", "title": "분실한 가방", "description": "검정 가방",
    }).json()["id"]
    candidate = client.post("/api/v1/posts", headers=headers(finder), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "습득한 가방", "description": "검정 가방",
    }).json()["id"]
    ranked = client.get(f"/api/v1/posts/{source}/ranked-candidates", headers=headers(owner))
    assert ranked.status_code == 200
    result = ranked.json()
    item = next(row for row in result["items"] if row["post"]["id"] == candidate)
    body = {
        "event_id": str(uuid4()), "event_type": "recommendation_impression",
        "visit_id": str(uuid4()), "occurred_at": datetime.now(timezone.utc).isoformat(),
        "run_id": result["run_id"], "source_post_id": source,
        "candidate_post_id": candidate, "rank": item["rank"],
    }
    assert client.post("/api/v1/events", headers=headers(owner), json=body).json()["accepted"] is True
    assert client.post("/api/v1/events", headers=headers(owner), json=body).json()["accepted"] is False
    assert client.post("/api/v1/events", headers=headers(owner), json={**body, "event_id": str(uuid4()), "rank": 999}).status_code == 422


def test_event_storage_failure_does_not_fail_post_creation(api_client):
    client, engine = api_client
    owner = create_author(engine, "logging-failure@skku.edu")
    EventLog.__table__.drop(engine)
    result = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "로그 실패 테스트", "description": "게시글은 저장돼야 함",
    })
    assert result.status_code == 201
    assert client.get(f"/api/v1/posts/{result.json()['id']}").status_code == 200


def test_withdrawal_removes_user_events_and_pending_pair(api_client):
    client, engine = api_client
    owner = create_author(engine, "erase-owner@skku.edu")
    requester = create_author(engine, "erase-requester@skku.edu")
    primary = client.post("/api/v1/posts", headers=headers(owner), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "LOST", "title": "분실물", "description": "설명",
    }).json()["id"]
    counterpart = client.post("/api/v1/posts", headers=headers(requester), json={
        "locations": [{"location_id": "nsc_student_center"}],
        "post_type": "FOUND", "title": "습득물", "description": "설명",
    }).json()["id"]
    room = client.post("/api/v1/chat/rooms", headers=headers(requester), json={"post_id": primary}).json()["id"]
    assert client.post(f"/api/v1/chat/rooms/{room}/return-pair", headers=headers(owner),
                       json={}).status_code == 200
    with Session(engine) as db:
        assert db.scalar(select(ReturnPair)) is not None
        assert db.scalar(select(EventLog).where(EventLog.user_id == owner)) is not None
        WithdrawalService.remove_rows(db, db.get(User, owner))
        db.commit()
        assert db.scalar(select(ReturnPair)) is None
        assert db.scalar(select(EventLog).where(EventLog.user_id == owner)) is None
