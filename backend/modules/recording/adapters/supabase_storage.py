"""Private Supabase Storage adapter using server-side service-role credentials."""

from __future__ import annotations

import httpx

from backend.modules.recording.ports.storage import (
    SignedUrlResult,
    StoragePort,
    StoredObjectMetadata,
)
from backend.platform.errors import ConflictError, DependencyError


class SupabaseStorageAdapter(StoragePort):
    """Private-bucket client for Supabase Storage REST API (never exposes service-role keys)."""

    def __init__(
        self,
        *,
        supabase_url: str | None,
        service_role_key: str | None,
        bucket_name: str,
        timeout_seconds: float = 20.0,
    ) -> None:
        self._base_url = supabase_url.rstrip("/") if supabase_url else ""
        self._service_role_key = service_role_key or ""
        self.bucket_name = bucket_name
        self._timeout = timeout_seconds

    def _ensure_configured(self) -> None:
        if not self._base_url or not self._service_role_key:
            raise DependencyError("Private Supabase Storage is not configured.")

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._service_role_key}",
            "apikey": self._service_role_key,
        }
        if extra:
            headers.update(extra)
        return headers

    def create_signed_download_url(
        self, object_key: str, *, expires_in_seconds: int
    ) -> SignedUrlResult:
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/sign/{self.bucket_name}/{object_key}"
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(
                    endpoint,
                    json={"expiresIn": expires_in_seconds},
                    headers=self._headers({"Content-Type": "application/json"}),
                )
            if resp.status_code >= 400:
                raise DependencyError(f"Storage sign failed with HTTP {resp.status_code}.")
            signed_path = resp.json().get("signedURL") or resp.json().get("signedUrl")
            if not signed_path:
                raise DependencyError("Storage provider did not return a signed URL.")
            full_url = (
                signed_path
                if str(signed_path).startswith("http")
                else f"{self._base_url}/storage/v1{signed_path}"
            )
            return SignedUrlResult(
                url=full_url,
                expires_in_seconds=expires_in_seconds,
                object_key=object_key,
            )
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage network error: {type(exc).__name__}.") from exc

    def upload_bytes(
        self,
        object_key: str,
        data: bytes,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/{self.bucket_name}/{object_key}"
        headers = self._headers(
            {
                "Content-Type": content_type,
                "x-upsert": "true" if upsert else "false",
            }
        )
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(endpoint, content=data, headers=headers)
            if resp.status_code == 409:
                raise ConflictError("Storage object already exists and overwrite is disabled.")
            if resp.status_code >= 400:
                raise DependencyError(f"Storage upload failed with HTTP {resp.status_code}.")
            return StoredObjectMetadata(
                bucket=self.bucket_name,
                object_key=object_key,
                size_bytes=len(data),
                content_type=content_type,
            )
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage upload network error: {type(exc).__name__}.") from exc

    def upload_file(
        self,
        object_key: str,
        file_path: str,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        """Stream a file from disk into private Supabase Storage with bounded chunk memory."""
        import os

        self._ensure_configured()
        file_size = os.path.getsize(file_path)
        endpoint = f"{self._base_url}/storage/v1/object/{self.bucket_name}/{object_key}"
        headers = self._headers(
            {
                "Content-Type": content_type,
                "Content-Length": str(file_size),
                "x-upsert": "true" if upsert else "false",
            }
        )

        def _file_iter():
            with open(file_path, "rb") as fp:
                while True:
                    block = fp.read(262_144)
                    if not block:
                        break
                    yield block

        try:
            with httpx.Client(timeout=max(self._timeout, 120.0)) as client:
                resp = client.post(endpoint, content=_file_iter(), headers=headers)
            if resp.status_code == 409:
                raise ConflictError("Storage object already exists and overwrite is disabled.")
            if resp.status_code >= 400:
                raise DependencyError(f"Storage upload failed with HTTP {resp.status_code}.")
            return StoredObjectMetadata(
                bucket=self.bucket_name,
                object_key=object_key,
                size_bytes=file_size,
                content_type=content_type,
            )
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage upload network error: {type(exc).__name__}.") from exc

    def download_bytes(self, object_key: str) -> bytes:
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/authenticated/{self.bucket_name}/{object_key}"
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.get(endpoint, headers=self._headers())
            if resp.status_code >= 400:
                raise DependencyError(f"Storage download failed with HTTP {resp.status_code}.")
            return resp.content
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage download error: {type(exc).__name__}.") from exc

    def download_to_file(self, object_key: str, dest_path: str) -> int:
        """Stream an object from private Supabase Storage directly to a local file."""
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/authenticated/{self.bucket_name}/{object_key}"
        total = 0
        try:
            with httpx.Client(timeout=max(self._timeout, 120.0)) as client:
                with client.stream("GET", endpoint, headers=self._headers()) as resp:
                    if resp.status_code >= 400:
                        raise DependencyError(f"Storage download failed with HTTP {resp.status_code}.")
                    with open(dest_path, "wb") as fp:
                        for chunk in resp.iter_bytes(chunk_size=262_144):
                            fp.write(chunk)
                            total += len(chunk)
            return total
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage download error: {type(exc).__name__}.") from exc

    def head_object(self, object_key: str) -> StoredObjectMetadata | None:
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/info/{self.bucket_name}/{object_key}"
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.get(endpoint, headers=self._headers())
            if resp.status_code == 404:
                return None
            if resp.status_code >= 400:
                raise DependencyError(f"Storage info failed with HTTP {resp.status_code}.")
            payload = resp.json()
            size = int(payload.get("size") or payload.get("metadata", {}).get("size") or 0)
            ctype = payload.get("contentType") or payload.get("metadata", {}).get("mimetype")
            return StoredObjectMetadata(
                bucket=self.bucket_name,
                object_key=object_key,
                size_bytes=size,
                content_type=ctype,
            )
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage head error: {type(exc).__name__}.") from exc

    def delete_object(self, object_key: str) -> bool:
        self._ensure_configured()
        endpoint = f"{self._base_url}/storage/v1/object/{self.bucket_name}"
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.request(
                    "DELETE",
                    endpoint,
                    json={"prefixes": [object_key]},
                    headers=self._headers({"Content-Type": "application/json"}),
                )
            if resp.status_code == 404:
                return False
            if resp.status_code >= 400:
                raise DependencyError(f"Storage delete failed with HTTP {resp.status_code}.")
            return True
        except httpx.HTTPError as exc:
            raise DependencyError(f"Storage delete error: {type(exc).__name__}.") from exc
