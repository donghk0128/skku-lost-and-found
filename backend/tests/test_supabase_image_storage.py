"""Storage protocol, request paths, and failure handling without network access."""

from uuid import uuid4

import httpx
import pytest

from app.core.errors import ApiError
from app.posts.storage import SupabaseImageStorage


@pytest.fixture()
def storage(monkeypatch):
    from app.core.config import Settings

    settings = Settings(database_url="sqlite://", jwt_secret_key="test-secret", supabase_url="https://example.supabase.co",
                        supabase_storage_key="test-server-key", supabase_storage_bucket="skku-images")
    monkeypatch.setattr("app.posts.storage.get_settings", lambda: settings)
    return SupabaseImageStorage("chat")


def test_upload_download_delete_private_object(storage, monkeypatch):
    key = f"{uuid4()}/{uuid4()}.png"
    calls = []

    def request(method, url, *, headers, content, timeout):
        calls.append((method, url, headers, content, timeout))
        return httpx.Response(200, content=b"bytes", request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", request)
    storage.upload(key, b"bytes", "image/png")
    assert storage.download(key) == b"bytes"
    storage.delete(key)
    assert [call[0] for call in calls] == ["POST", "GET", "DELETE"]
    assert calls[0][1].endswith(f"/storage/v1/object/skku-images/chat/{key}")
    assert calls[1][1].endswith(f"/storage/v1/object/authenticated/skku-images/chat/{key}")
    assert all(call[2] == {"apikey": "test-server-key"} or call[2] ==
               {"apikey": "test-server-key", "Content-Type": "image/png"} for call in calls)


def test_storage_missing_object_and_invalid_key(storage, monkeypatch):
    key = f"{uuid4()}/{uuid4()}.png"
    monkeypatch.setattr(httpx, "request", lambda method, url, **kwargs: httpx.Response(
        404, request=httpx.Request(method, url)))
    with pytest.raises(ApiError) as error:
        storage.download(key)
    assert error.value.status_code == 404
    with pytest.raises(ApiError) as error:
        storage.upload("../outside.png", b"bytes", "image/png")
    assert error.value.status_code == 500


def test_supabase_missing_object_reported_as_400(storage, monkeypatch):
    key = f"{uuid4()}/{uuid4()}.png"
    monkeypatch.setattr(httpx, "request", lambda method, url, **kwargs: httpx.Response(
        400, json={"statusCode": "404", "error": "not_found", "code": "NoSuchKey"},
        request=httpx.Request(method, url)))
    with pytest.raises(ApiError) as error:
        storage.download(key)
    assert error.value.status_code == 404
    storage.delete(key)
