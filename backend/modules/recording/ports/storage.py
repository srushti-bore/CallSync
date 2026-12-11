"""Provider-independent private object storage port for recordings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SignedUrlResult:
    """Short-lived authorized storage URL (never public)."""

    url: str
    expires_in_seconds: int
    object_key: str


@dataclass(frozen=True)
class StoredObjectMetadata:
    """Metadata verified against private object storage."""

    bucket: str
    object_key: str
    size_bytes: int
    content_type: str | None = None


class StoragePort(Protocol):
    """Port interface implemented by SupabaseStorageAdapter and test doubles."""

    bucket_name: str

    def create_signed_download_url(
        self, object_key: str, *, expires_in_seconds: int
    ) -> SignedUrlResult:
        """Issue a short-lived private download URL."""
        ...

    def upload_bytes(
        self,
        object_key: str,
        data: bytes,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        """Upload raw bytes into a private bucket without overwriting unless explicitly allowed."""
        ...

    def upload_file(
        self,
        object_key: str,
        file_path: str,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        """Stream a local file from disk into private storage without holding full file in RAM."""
        ...

    def download_bytes(self, object_key: str) -> bytes:
        """Download raw object bytes from the private bucket."""
        ...

    def download_to_file(self, object_key: str, dest_path: str) -> int:
        """Stream an object from private storage directly to a local file, returning byte count."""
        ...

    def head_object(self, object_key: str) -> StoredObjectMetadata | None:
        """Return object metadata if present in the private bucket, else None."""
        ...

    def delete_object(self, object_key: str) -> bool:
        """Delete an object from the private bucket idempotently."""
        ...
