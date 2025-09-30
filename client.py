"""Client helper for interacting with the photo-api service."""
from __future__ import annotations

import logging
import mimetypes
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)


class PhotoApiClientError(RuntimeError):
    """Raised when the photo API client encounters an unrecoverable error."""


@dataclass
class PresignedUpload:
    url: str
    fields: Dict[str, Any]
    key: str


class PhotoApiClient:
    """Thin wrapper around the photo-api HTTP endpoints."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: int = 30,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.session = session or requests.Session()

    # ------------------------------------------------------------------
    # HTTP utilities
    def _auth_headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _request(self, method: str, endpoint: str, **kwargs: Any) -> requests.Response:
        headers = dict(kwargs.pop("headers", {}))
        headers.update(self._auth_headers())
        url = f"{self.base_url}{endpoint}"
        response = self.session.request(method, url, headers=headers, timeout=self.timeout, **kwargs)
        return response

    # ------------------------------------------------------------------
    # API methods
    def init_upload(
        self,
        *,
        content_type: str,
        max_bytes: int,
        key_prefix: Optional[str] = None,
    ) -> PresignedUpload:
        payload = {
            "content_type": content_type,
            "max_bytes": max_bytes,
            "key_prefix": key_prefix,
        }
        logger.debug("Requesting presigned upload: %s", payload)
        response = self._request("POST", "/uploads/init", json=payload)
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise PhotoApiClientError(f"Failed to init upload: {response.text}") from exc

        data = response.json()
        return PresignedUpload(url=data["url"], fields=data["fields"], key=data["key"])

    def upload_file(self, presign: PresignedUpload, file_path: str, content_type: str) -> None:
        logger.debug("Uploading %s to %s", file_path, presign.url)
        with open(file_path, "rb") as fh:
            files = {"file": (os.path.basename(file_path), fh, content_type)}
            resp = requests.post(presign.url, data=presign.fields, files=files)
        if resp.status_code not in (200, 201, 204):
            raise PhotoApiClientError(
                f"Failed to upload {file_path} to S3 (status={resp.status_code}): {resp.text}"
            )

    def start_job(self, *, key: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        payload: Dict[str, Any] = {"key": key}
        if metadata:
            payload["job_metadata"] = metadata
        logger.debug("Starting job for key=%s metadata=%s", key, metadata)
        response = self._request("POST", "/jobs/from-upload", json=payload)
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise PhotoApiClientError(f"Failed to start job for {key}: {response.text}") from exc
        data = response.json()
        return data["job_id"]

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        response = self._request("GET", f"/jobs/{job_id}")
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise PhotoApiClientError(f"Failed to fetch status for {job_id}: {response.text}") from exc
        return response.json()

    def close(self) -> None:
        self.session.close()


# ----------------------------------------------------------------------
# Helper functions

def guess_content_type(path: str) -> str:
    """Best-effort MIME type detection with sensible fallbacks."""
    content_type, _ = mimetypes.guess_type(path)
    if content_type:
        return content_type

    # Manual overrides for types that mimetypes may miss
    ext = os.path.splitext(path)[1].lower()
    if ext in {".heic", ".heif"}:
        return "image/heic"
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    if ext == ".png":
        return "image/png"
    return "application/octet-stream"


__all__ = [
    "PhotoApiClient",
    "PhotoApiClientError",
    "PresignedUpload",
    "guess_content_type",
]
