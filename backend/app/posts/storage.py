"""Store image bytes using provider-neutral keys from the post_images table."""

from pathlib import Path
from typing import Protocol
from uuid import UUID

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError


class ImageStorage(Protocol):
    def upload(self, storage_key: str, content: bytes, content_type: str) -> None: ...
    def download(self, storage_key: str) -> bytes: ...
    def delete(self, storage_key: str) -> None: ...


def validate_storage_key(storage_key: str) -> None:
    parts = storage_key.split("/")
    if len(parts) != 2 or "\\" in storage_key:
        raise ApiError(500, "invalid_storage_key", "사진 저장 경로가 올바르지 않습니다.")
    try:
        UUID(parts[0])
        UUID(parts[1].rsplit(".", 1)[0])
    except (ValueError, IndexError) as error:
        raise ApiError(500, "invalid_storage_key", "사진 저장 경로가 올바르지 않습니다.") from error
    if not parts[1].endswith((".jpg", ".png", ".webp")):
        raise ApiError(500, "invalid_storage_key", "사진 저장 경로가 올바르지 않습니다.")


class SupabaseImageStorage:
    def __init__(self, prefix: str) -> None:
        settings = get_settings()
        if not settings.supabase_url or not settings.supabase_storage_key:
            raise ApiError(503, "storage_not_configured", "사진 저장소가 설정되지 않았습니다.")
        self.url = settings.supabase_url.rstrip("/")
        self.key = settings.supabase_storage_key
        self.bucket = settings.supabase_storage_bucket
        self.prefix = prefix

    def _url(self, storage_key: str, *, authenticated: bool = False) -> str:
        validate_storage_key(storage_key)
        route = "object/authenticated" if authenticated else "object"
        return f"{self.url}/storage/v1/{route}/{self.bucket}/{self.prefix}/{storage_key}"

    def _request(self, method: str, url: str, *, content: bytes | None = None,
                 content_type: str | None = None) -> httpx.Response:
        headers = {"apikey": self.key}
        if content_type:
            headers["Content-Type"] = content_type
        try:
            return httpx.request(method, url, headers=headers, content=content, timeout=15)
        except httpx.RequestError as error:
            raise ApiError(502, "storage_unavailable", "사진 저장소에 연결할 수 없습니다.") from error

    def upload(self, storage_key: str, content: bytes, content_type: str) -> None:
        response = self._request("POST", self._url(storage_key), content=content, content_type=content_type)
        if response.status_code == 409 or (response.status_code == 400 and "already exists" in response.text.lower()):
            raise ApiError(409, "image_exists", "사진 경로가 이미 사용 중입니다.")
        if not response.is_success:
            raise ApiError(502, "storage_unavailable", "사진 저장에 실패했습니다.")

    @staticmethod
    def _not_found(response: httpx.Response) -> bool:
        if response.status_code == 404:
            return True
        if response.status_code != 400:
            return False
        try:
            return str(response.json().get("statusCode")) == "404"
        except (ValueError, AttributeError):
            return False

    def download(self, storage_key: str) -> bytes:
        response = self._request("GET", self._url(storage_key, authenticated=True))
        if self._not_found(response):
            raise ApiError(404, "post_image_not_found", "사진 파일을 찾을 수 없습니다.")
        if not response.is_success:
            raise ApiError(502, "storage_unavailable", "사진을 읽을 수 없습니다.")
        return response.content

    def delete(self, storage_key: str) -> None:
        response = self._request("DELETE", self._url(storage_key))
        if not self._not_found(response) and not response.is_success:
            raise ApiError(502, "storage_unavailable", "사진 삭제에 실패했습니다.")


class LocalPostImageStorage:
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or Path(get_settings().post_image_dir)).resolve()

    def _path(self, storage_key: str) -> Path:
        validate_storage_key(storage_key)
        parts = storage_key.split("/")
        path = (self.root / parts[0] / parts[1]).resolve()
        if not path.is_relative_to(self.root):
            raise ApiError(500, "invalid_storage_key", "사진 저장 경로가 올바르지 않습니다.")
        return path

    def upload(self, storage_key: str, content: bytes, content_type: str) -> None:
        path = self._path(storage_key)
        created = False
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as file:
                created = True
                file.write(content)
        except FileExistsError as error:
            raise ApiError(409, "image_exists", "사진 경로가 이미 사용 중입니다.") from error
        except OSError as error:
            if created:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise ApiError(502, "storage_unavailable", "사진 저장에 실패했습니다.") from error

    def download(self, storage_key: str) -> bytes:
        path = self._path(storage_key)
        try:
            return path.read_bytes()
        except FileNotFoundError as error:
            raise ApiError(404, "post_image_not_found", "사진 파일을 찾을 수 없습니다.") from error
        except OSError as error:
            raise ApiError(502, "storage_unavailable", "사진을 읽을 수 없습니다.") from error

    def delete(self, storage_key: str) -> None:
        path = self._path(storage_key)
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            raise ApiError(502, "storage_unavailable", "사진 삭제에 실패했습니다.") from error


def get_post_image_storage() -> ImageStorage:
    return SupabaseImageStorage("posts")
