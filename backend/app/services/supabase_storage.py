"""Small server-side client for the Supabase Storage REST API."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.core.settings import get_settings


class SupabaseStorageError(RuntimeError):
    """Raised when Supabase Storage cannot complete an operation."""


def _settings():
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise SupabaseStorageError("Supabase Storage is not configured.")
    return settings


def _request(method: str, path: str, *, body: bytes | None = None, content_type: str | None = None):
    settings = _settings()
    base_url = settings.supabase_url.rstrip("/")
    bucket = quote(settings.supabase_storage_bucket, safe="")
    object_path = quote(path.lstrip("/"), safe="/")
    url = f"{base_url}/storage/v1/object/{bucket}/{object_path}"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
    }
    if content_type:
        headers["Content-Type"] = content_type
    if method == "POST":
        headers["x-upsert"] = "true"
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=60) as response:
            return response.read()
    except (HTTPError, URLError, TimeoutError) as exc:
        # Avoid including request headers or credentials in propagated errors.
        status = getattr(exc, "code", None)
        raise SupabaseStorageError(f"Supabase Storage request failed (HTTP {status or 'connection error'}).") from exc


def upload_file(local_path, object_path: str, content_type: str = "text/csv") -> None:
    with open(local_path, "rb") as source:
        _request("POST", object_path, body=source.read(), content_type=content_type)


def download_file(object_path: str) -> bytes:
    return _request("GET", object_path)


def delete_files(object_paths: list[str]) -> None:
    if not object_paths:
        return
    settings = _settings()
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{quote(settings.supabase_storage_bucket, safe='')}"
    body = json.dumps({"prefixes": [path.lstrip("/") for path in object_paths]}).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        },
        method="DELETE",
    )
    try:
        with urlopen(request, timeout=60):
            pass
    except (HTTPError, URLError, TimeoutError) as exc:
        status = getattr(exc, "code", None)
        raise SupabaseStorageError(f"Supabase Storage delete failed (HTTP {status or 'connection error'}).") from exc
