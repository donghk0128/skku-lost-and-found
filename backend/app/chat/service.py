"""Chat rules. All mutations lock post first, then room, in a single transaction."""

from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.chat.model import ChatMessage, ChatMessageImage, ChatRoom, ChatRoomMember, ReturnPair
from app.chat.schemas import MessageImageResponse, MessageResponse, RoomResponse, ReturnPairResponse
from app.core.errors import ApiError
from app.posts.model import Post, now_utc
from app.posts.storage import ImageStorage, SupabaseImageStorage
from app.posts.storage_jobs import queue_deletion, stage_uploads
from app.users.model import User


def get_chat_image_storage() -> ImageStorage:
    return SupabaseImageStorage("chat")


def lock_post(db: Session, post_id: UUID) -> Post:
    post = db.scalar(select(Post).where(Post.id == post_id).with_for_update().execution_options(populate_existing=True))
    if post is None:
        raise ApiError(404, "post_not_found", "게시글을 찾을 수 없습니다.")
    return post


def cancel_pending_returns(db: Session, post_ids: set[UUID]) -> None:
    """A completed post invalidates requests in all of its conversations."""
    room_ids = select(ChatRoom.id).where(ChatRoom.post_id.in_(post_ids))
    for pair in db.scalars(select(ReturnPair).where(
        ReturnPair.status == "PENDING",
        or_(ReturnPair.room_id.in_(room_ids), ReturnPair.lost_post_id.in_(post_ids),
            ReturnPair.found_post_id.in_(post_ids)),
    )):
        db.delete(pair)


def message_response(message: ChatMessage) -> MessageResponse:
    images = [MessageImageResponse(
        id=image.id, position=image.position, content_type=image.content_type,
        image_url=f"/api/v1/chat/rooms/{message.room_id}/messages/{message.id}/images/{image.id}",
    ) for image in message.images]
    return MessageResponse(
        **{name: getattr(message, name) for name in ("id", "room_id", "sender_id", "sequence", "message_type", "content", "linked_post_id", "linked_post_title", "created_at", "client_message_id")},
        images=images, image_url=images[0].image_url if images else None,
        image_content_type=images[0].content_type if images else None,
    )


def append_system_message(db: Session, room: ChatRoom, actor_id: UUID, code: str,
                          linked_post: Post | None = None) -> None:
    sequence = (db.scalar(select(func.max(ChatMessage.sequence)).where(ChatMessage.room_id == room.id)) or 0) + 1
    db.add(ChatMessage(room_id=room.id, sender_id=actor_id, sequence=sequence,
                       message_type="SYSTEM", content=code,
                       linked_post_id=linked_post.id if linked_post else None,
                       linked_post_title=linked_post.title if linked_post else None))
    db.flush()


def delete_abandoned_room(db: Session, room: ChatRoom) -> None:
    """Caller holds the post/room locks and has verified nobody remains."""
    from app.notifications.model import ChatPushDelivery, ChatPushNotification

    message_ids = select(ChatMessage.id).where(ChatMessage.room_id == room.id)
    for key in db.scalars(select(ChatMessageImage.storage_key).where(ChatMessageImage.message_id.in_(message_ids))):
        queue_deletion(db, "chat", key)
    notification_ids = select(ChatPushNotification.id).where(ChatPushNotification.room_id == room.id)
    db.execute(delete(ChatPushDelivery).where(ChatPushDelivery.notification_id.in_(notification_ids)))
    db.execute(delete(ChatPushNotification).where(ChatPushNotification.room_id == room.id))
    db.execute(delete(ReturnPair).where(ReturnPair.room_id == room.id, ReturnPair.status == "PENDING"))
    db.execute(update(ReturnPair).where(ReturnPair.room_id == room.id).values(room_id=None))
    db.execute(delete(ChatMessageImage).where(ChatMessageImage.message_id.in_(message_ids)))
    db.execute(delete(ChatMessage).where(ChatMessage.room_id == room.id))
    db.execute(delete(ChatRoomMember).where(ChatRoomMember.room_id == room.id))
    db.delete(room)
    db.flush()


class ChatService:
    MAX_IMAGE_BYTES = 5 * 1024 * 1024
    MAX_UPLOAD_BYTES = 50 * 1024 * 1024
    MAX_IMAGES_PER_MESSAGE = 10

    @staticmethod
    def member_room(db: Session, room_id: UUID, user_id: UUID, *, lock: bool = False) -> tuple[ChatRoom, ChatRoomMember]:
        room = db.get(ChatRoom, room_id)
        member = db.get(ChatRoomMember, (room_id, user_id))
        if room is None or member is None or user_id not in (room.owner_id, room.requester_id):
            raise ApiError(404, "chat_room_not_found", "채팅방을 찾을 수 없습니다.")
        if lock:
            # Withdrawal may remove the post while we wait. Re-read the room after
            # the post lock instead of rejecting the surviving member's history.
            if room.post_id is not None:
                db.scalar(select(Post).where(Post.id == room.post_id).with_for_update())
            room = db.scalar(select(ChatRoom).where(ChatRoom.id == room_id).with_for_update().execution_options(populate_existing=True))
            member = db.scalar(select(ChatRoomMember).where(
                ChatRoomMember.room_id == room_id, ChatRoomMember.user_id == user_id,
            ).with_for_update().execution_options(populate_existing=True))
            if room is None or member is None:
                raise ApiError(404, "chat_room_not_found", "채팅방을 찾을 수 없습니다.")
        return room, member

    @staticmethod
    def room_response(db: Session, room: ChatRoom, member: ChatRoomMember) -> RoomResponse:
        post = db.get(Post, room.post_id) if room.post_id else None
        other_id = room.requester_id if member.user_id == room.owner_id else room.owner_id
        other = db.get(User, other_id) if other_id else None
        post_deleted = post is None or post.deleted_at is not None
        latest = db.scalar(select(ChatMessage).where(ChatMessage.room_id == room.id).order_by(ChatMessage.sequence.desc()).limit(1))
        unread = db.scalar(select(func.count()).select_from(ChatMessage).where(
            ChatMessage.room_id == room.id, or_(ChatMessage.sender_id.is_(None), ChatMessage.sender_id != member.user_id),
            ChatMessage.sequence > member.last_read_sequence,
        )) or 0
        pair = db.scalar(select(ReturnPair).where(ReturnPair.room_id == room.id))
        return_pair = None
        if pair is not None:
            counterpart_id = pair.found_post_id if post and post.post_type == "LOST" else pair.lost_post_id
            counterpart = db.get(Post, counterpart_id) if counterpart_id else None
            return_pair = ReturnPairResponse(
                id=pair.id, lost_post_id=pair.lost_post_id, found_post_id=pair.found_post_id,
                counterpart_post_id=counterpart_id,
                counterpart_post_title=counterpart.title if counterpart else None,
                proposed_by_id=pair.proposed_by_id, status=pair.status, confirmed_at=pair.confirmed_at,
            )
        return RoomResponse(
            **{name: getattr(room, name) for name in ("id", "post_id", "owner_id", "requester_id", "status", "close_reason", "closed_at", "created_at")},
            last_read_sequence=member.last_read_sequence, last_read_at=member.last_read_at,
            post_title="삭제된 게시물입니다." if post_deleted else post.title,
            post_status=None if post_deleted else post.status,
            post_deleted=post_deleted, other_withdrawn=other is None,
            other_nickname="탈퇴한 사용자" if other is None else other.nickname,
            is_hidden=member.is_hidden, unread_count=unread,
            last_message=message_response(latest) if latest else None,
            return_pair=return_pair,
        )

    @staticmethod
    def create(db: Session, post_id: UUID, user_id: UUID) -> RoomResponse:
        post = lock_post(db, post_id)
        if post.deleted_at is not None:
            raise ApiError(404, "post_not_found", "게시글을 찾을 수 없습니다.")
        if post.author_id == user_id:
            raise ApiError(422, "self_chat", "본인 게시글에는 채팅을 시작할 수 없습니다.")
        if post.status != "OPEN":
            raise ApiError(409, "post_completed", "완료된 게시글에는 채팅을 시작할 수 없습니다.")
        existing = db.scalar(select(ChatRoom).where(ChatRoom.post_id == post_id, ChatRoom.requester_id == user_id))
        if existing is not None:
            member = db.get(ChatRoomMember, (existing.id, user_id))
            if existing.status == "ACTIVE":
                member.is_hidden = False
            db.commit()
            return ChatService.room_response(db, existing, member)
        room = ChatRoom(post_id=post_id, owner_id=post.author_id, requester_id=user_id)
        db.add(room)
        db.flush()
        members = [ChatRoomMember(room_id=room.id, user_id=uid) for uid in (post.author_id, user_id)]
        db.add_all(members)
        db.commit()
        return ChatService.room_response(db, room, members[1])

    @staticmethod
    def list_rooms(db: Session, user_id: UUID, limit: int, offset: int) -> tuple[list[RoomResponse], int]:
        filters = [ChatRoomMember.user_id == user_id, ChatRoomMember.is_hidden.is_(False)]
        total = db.scalar(select(func.count()).select_from(ChatRoomMember).where(*filters)) or 0
        last_sent = select(func.max(ChatMessage.created_at)).where(ChatMessage.room_id == ChatRoom.id).correlate(ChatRoom).scalar_subquery()
        rows = db.execute(select(ChatRoom, ChatRoomMember).join(ChatRoomMember).where(*filters)
            .order_by(func.coalesce(last_sent, ChatRoom.created_at).desc(), ChatRoom.id.desc()).limit(limit).offset(offset)).all()
        return [ChatService.room_response(db, room, member) for room, member in rows], total

    @staticmethod
    def messages(db: Session, room_id: UUID, user_id: UUID, after: int, limit: int) -> list[ChatMessage]:
        ChatService.member_room(db, room_id, user_id)
        return list(db.scalars(select(ChatMessage).where(ChatMessage.room_id == room_id, ChatMessage.sequence > after)
            .order_by(ChatMessage.sequence).limit(limit)).all())

    @staticmethod
    def send(db: Session, room_id: UUID, user_id: UUID, content: str | None = None,
             image: bytes | None = None, content_type: str | None = None,
             images: list[tuple[bytes, str]] | None = None, client_message_id: str | None = None) -> MessageResponse:
        room, _ = ChatService.member_room(db, room_id, user_id)
        uploads = images if images is not None else ([(image, content_type or "")] if image is not None else [])
        content = content.strip() if content is not None else None
        content = content or None
        if content is not None and len(content) > 2000:
            raise ApiError(422, "invalid_message", "메시지는 1~2000자로 입력해 주세요.")
        if not uploads and content is None:
            raise ApiError(422, "invalid_message", "메시지 또는 사진을 선택해 주세요.")
        if sum(len(data) for data, _ in uploads) > ChatService.MAX_UPLOAD_BYTES:
            raise ApiError(422, "chat_images_too_large", "한 번에 보내는 사진은 총 50MiB 이하여야 합니다.")
        if len(uploads) > ChatService.MAX_IMAGES_PER_MESSAGE:
            raise ApiError(422, "chat_image_limit", "사진은 한 번에 최대 10장까지 보낼 수 있습니다.")
        from app.posts.service import PostService
        validated = []
        fingerprint = sha256((content or "").encode())
        for data, mime in uploads:
            image_type = PostService.IMAGE_TYPES.get(mime)
            if not data or len(data) > ChatService.MAX_IMAGE_BYTES or image_type is None or not image_type[1](data):
                raise ApiError(422, "invalid_chat_image", "JPEG, PNG, WebP 사진(장당 최대 5MiB)을 선택해 주세요.")
            fingerprint.update(mime.encode())
            fingerprint.update(len(data).to_bytes(8, "big"))
            fingerprint.update(data)
            validated.append((data, mime, image_type[0]))
        digest = fingerprint.hexdigest()
        if client_message_id is not None:
            if not 1 <= len(client_message_id) <= 64:
                raise ApiError(422, "invalid_client_message_id", "전송 식별자가 올바르지 않습니다.")
            existing = db.scalar(select(ChatMessage).where(
                ChatMessage.room_id == room_id, ChatMessage.sender_id == user_id,
                ChatMessage.client_message_id == client_message_id,
            ))
            if existing is not None:
                if existing.upload_fingerprint != digest:
                    raise ApiError(409, "message_payload_conflict", "전송 내용이 변경되었습니다. 다시 전송해 주세요.")
                return message_response(existing)
        if room.status != "ACTIVE":
            raise ApiError(409, "chat_room_closed", "종료된 채팅방에는 메시지를 보낼 수 없습니다.")
        storage = get_chat_image_storage() if uploads else None
        keys = [f"{room_id}/{uuid4()}{extension}" for _, _, extension in validated]
        jobs = []
        if uploads:
            db.rollback()  # Release the initial read transaction before network I/O.
            jobs = stage_uploads(db, "chat", keys)
        written = []
        try:
            for key, (data, mime, _) in zip(keys, validated):
                storage.upload(key, data, mime)
                written.append(key)
            room, _ = ChatService.member_room(db, room_id, user_id, lock=True)
            if client_message_id is not None:
                existing = db.scalar(select(ChatMessage).where(
                    ChatMessage.room_id == room_id, ChatMessage.sender_id == user_id,
                    ChatMessage.client_message_id == client_message_id,
                ))
                if existing is not None:
                    if existing.upload_fingerprint != digest:
                        raise ApiError(409, "message_payload_conflict", "전송 내용이 변경되었습니다. 다시 전송해 주세요.")
                    result = message_response(existing)
                    db.rollback()
                    for key in written:
                        try:
                            storage.delete(key)
                        except ApiError:
                            pass
                    return result
            if room.status != "ACTIVE":
                raise ApiError(409, "chat_room_closed", "종료된 채팅방에는 메시지를 보낼 수 없습니다.")
            sequence = (db.scalar(select(func.max(ChatMessage.sequence)).where(ChatMessage.room_id == room_id)) or 0) + 1
            message = ChatMessage(
                room_id=room_id, sender_id=user_id, sequence=sequence,
                message_type="IMAGE" if uploads else "TEXT", content=content,
                client_message_id=client_message_id, upload_fingerprint=digest if client_message_id else None,
            )
            for position, (key, (_, mime, _)) in enumerate(zip(keys, validated)):
                message.images.append(ChatMessageImage(storage_key=key, content_type=mime, position=position))
            db.add(message)
            db.flush()
            from app.notifications.service import enqueue_chat_notification
            enqueue_chat_notification(db, room, message)
            for job in jobs:
                db.delete(job)
            db.commit()
        except Exception:
            db.rollback()
            for key in written:
                try:
                    storage.delete(key)
                except ApiError:
                    pass
            raise
        return message_response(message)

    @staticmethod
    def close(db: Session, room_id: UUID, user_id: UUID, reason: str) -> RoomResponse:
        if reason != "GENERAL":
            raise ApiError(422, "invalid_close_reason", "나가기만 채팅방을 종료할 수 있습니다.")
        room, member = ChatService.member_room(db, room_id, user_id, lock=True)
        pending = db.scalar(select(ReturnPair).where(ReturnPair.room_id == room_id, ReturnPair.status == "PENDING"))
        if pending is not None:
            db.delete(pending)
        if room.status != "CLOSED":
            room.status, room.close_reason, room.closed_at = "CLOSED", reason, now_utc()
            append_system_message(db, room, user_id, "USER_LEFT")
        member.is_hidden = True
        db.flush()
        response = ChatService.room_response(db, room, member)
        remaining = db.scalar(select(ChatRoomMember.user_id).where(
            ChatRoomMember.room_id == room_id, ChatRoomMember.is_hidden.is_(False),
        ).limit(1))
        if remaining is None:
            delete_abandoned_room(db, room)
        db.commit()
        return response
    @staticmethod
    def pair_candidates(db: Session, room_id: UUID, user_id: UUID) -> list[Post]:
        room, _ = ChatService.member_room(db, room_id, user_id)
        primary = db.get(Post, room.post_id) if room.post_id else None
        if room.status != "ACTIVE" or primary is None or primary.status != "OPEN" or user_id != room.requester_id:
            return []
        return list(db.scalars(select(Post).where(
            Post.author_id == room.requester_id, Post.post_type != primary.post_type,
            Post.status == "OPEN", Post.deleted_at.is_(None), Post.id != primary.id,
        ).order_by(Post.created_at.desc()).limit(100)))

    @staticmethod
    def propose_pair(db: Session, room_id: UUID, user_id: UUID, counterpart_post_id: UUID | None) -> RoomResponse:
        room, member = ChatService.member_room(db, room_id, user_id, lock=True)
        if room.status != "ACTIVE":
            raise ApiError(409, "chat_room_closed", "종료된 채팅방입니다.")
        primary = db.get(Post, room.post_id)
        if primary is None or primary.status != "OPEN" or primary.deleted_at is not None:
            raise ApiError(409, "post_completed", "완료된 게시글은 다시 반환 완료할 수 없습니다.")
        existing = db.scalar(select(ReturnPair).where(ReturnPair.room_id == room_id))
        if existing is not None:
            existing_counterpart_id = existing.found_post_id if primary.post_type == "LOST" else existing.lost_post_id
            if existing.proposed_by_id == user_id and counterpart_post_id == existing_counterpart_id:
                return ChatService.room_response(db, room, member)
            raise ApiError(409, "return_pair_pending", "이미 확인 요청이 있습니다.")
        if counterpart_post_id is not None and counterpart_post_id not in {p.id for p in ChatService.pair_candidates(db, room_id, user_id)}:
            raise ApiError(422, "invalid_return_pair", "본인의 진행 중인 반대 유형 게시글을 선택해 주세요.")
        pair = ReturnPair(
            room_id=room_id, proposed_by_id=user_id,
            lost_post_id=primary.id if primary.post_type == "LOST" else counterpart_post_id,
            found_post_id=primary.id if primary.post_type == "FOUND" else counterpart_post_id,
        )
        db.add(pair)
        try:
            linked_post = db.get(Post, counterpart_post_id) if counterpart_post_id else None
            append_system_message(db, room, user_id, "RETURN_REQUESTED", linked_post)
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ApiError(409, "return_pair_pending", "이미 확인 요청이 있습니다.")
        return ChatService.room_response(db, room, member)

    @staticmethod
    def reject_pair(db: Session, room_id: UUID, user_id: UUID) -> RoomResponse:
        room, member = ChatService.member_room(db, room_id, user_id, lock=True)
        pair = db.scalar(select(ReturnPair).where(ReturnPair.room_id == room_id, ReturnPair.status == "PENDING"))
        if pair is None:
            raise ApiError(404, "return_pair_not_found", "확인 요청이 없습니다.")
        notice = "RETURN_CANCELLED" if pair.proposed_by_id == user_id else "RETURN_REJECTED"
        db.delete(pair)
        append_system_message(db, room, user_id, notice)
        db.commit()
        return ChatService.room_response(db, room, member)

    @staticmethod
    def confirm_pair(db: Session, room_id: UUID, user_id: UUID, counterpart_post_id: UUID | None = None) -> RoomResponse:
        room, member = ChatService.member_room(db, room_id, user_id, lock=True)
        pair = db.scalar(select(ReturnPair).where(ReturnPair.room_id == room_id).with_for_update())
        if pair is None:
            raise ApiError(404, "return_pair_not_found", "확인 요청이 없습니다.")
        if pair.status == "CONFIRMED":
            return ChatService.room_response(db, room, member)
        if user_id == pair.proposed_by_id:
            raise ApiError(403, "self_confirmation", "상대방의 확인이 필요합니다.")
        primary = db.get(Post, room.post_id)
        if primary is None:
            raise ApiError(409, "return_pair_unavailable", "게시글을 확인할 수 없습니다.")
        counterpart_id = pair.found_post_id if primary.post_type == "LOST" else pair.lost_post_id
        if counterpart_post_id is not None:
            if counterpart_id is not None or counterpart_post_id not in {p.id for p in ChatService.pair_candidates(db, room_id, user_id)}:
                raise ApiError(422, "invalid_return_pair", "본인의 진행 중인 반대 유형 게시글을 선택해 주세요.")
            counterpart_id = counterpart_post_id
        counterpart = lock_post(db, counterpart_id) if counterpart_id else None
        if (room.status != "ACTIVE" or primary.status != "OPEN" or primary.deleted_at is not None
                or (counterpart is not None and (counterpart.status != "OPEN" or counterpart.deleted_at is not None))):
            raise ApiError(409, "return_pair_unavailable", "게시글 상태가 변경되어 확인할 수 없습니다.")
        if counterpart is not None and {primary.author_id, counterpart.author_id} != {room.owner_id, room.requester_id}:
            raise ApiError(409, "return_pair_unavailable", "채팅 참여자의 게시글이 아닙니다.")
        now = now_utc()
        pair.status, pair.confirmed_at = "CONFIRMED", now
        if counterpart is not None:
            if primary.post_type == "LOST":
                pair.found_post_id = counterpart.id
            else:
                pair.lost_post_id = counterpart.id
            counterpart.status = "COMPLETED"
        primary.status = "COMPLETED"
        db.flush()
        completed_ids = {primary.id}
        if counterpart is not None:
            completed_ids.add(counterpart.id)
        cancel_pending_returns(db, completed_ids)
        append_system_message(db, room, user_id, "RETURN_APPROVAL_SENT",
                              counterpart if counterpart_post_id is not None else None)
        append_system_message(db, room, user_id, "RETURN_APPROVED")
        db.commit()
        return ChatService.room_response(db, room, member)

    @staticmethod
    def read(db: Session, room_id: UUID, user_id: UUID, sequence: int) -> RoomResponse:
        room, member = ChatService.member_room(db, room_id, user_id, lock=True)
        latest = db.scalar(select(func.max(ChatMessage.sequence)).where(ChatMessage.room_id == room_id)) or 0
        if sequence > latest:
            raise ApiError(422, "invalid_read_sequence", "존재하는 메시지까지만 읽음 처리할 수 있습니다.")
        if sequence > member.last_read_sequence:
            member.last_read_sequence, member.last_read_at = sequence, now_utc()
        db.commit()
        return ChatService.room_response(db, room, member)
