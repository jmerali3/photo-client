"""Utility script to push images from a local folder to the photo-api backend."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, Iterable, Optional

from client import PhotoApiClient, PhotoApiClientError, guess_content_type


def load_local_env() -> None:
    """Populate os.environ with values from photo-client/.env if present."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_local_env()

# ---------------------------------------------------------------------------
# User-editable configuration (v1 convenience)
SOURCE_DIRECTORY = Path("/path/to/your/images")  # <-- update this before running
API_BASE_URL = os.getenv("PHOTO_API_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("PHOTO_API_KEY", "dev-api-key-replace-me-in-production")
KEY_PREFIX = os.getenv("PHOTO_API_KEY_PREFIX", "manual-uploads")
DEFAULT_AUTHOR = os.getenv("PHOTO_DEFAULT_AUTHOR", "")
DEFAULT_TITLE = os.getenv("PHOTO_DEFAULT_TITLE", "")
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}

# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("photo-client")


def iter_image_files(directory: Path) -> Iterable[Path]:
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield path


def build_metadata() -> Optional[Dict[str, str]]:
    """Return metadata based on manually configured defaults."""
    metadata: Dict[str, str] = {}

    if DEFAULT_AUTHOR.strip():
        metadata["author"] = DEFAULT_AUTHOR.strip()

    if DEFAULT_TITLE.strip():
        metadata["title"] = DEFAULT_TITLE.strip()

    return metadata or None


def process_file(client: PhotoApiClient, path: Path) -> Optional[str]:
    content_type = guess_content_type(str(path))
    file_size = path.stat().st_size

    logger.info("Preparing upload for %s (%s, %d bytes)", path, content_type, file_size)
    presign = client.init_upload(content_type=content_type, max_bytes=file_size, key_prefix=KEY_PREFIX)

    try:
        client.upload_file(presign, str(path), content_type)
    except PhotoApiClientError:
        raise
    except Exception as exc:  # Capture unexpected errors (e.g., network issues)
        raise PhotoApiClientError(f"Unexpected error uploading {path}: {exc}") from exc

    metadata = build_metadata()
    job_id = client.start_job(key=presign.key, metadata=metadata)
    logger.info("Started job %s for %s", job_id, path.name)
    return job_id


def main() -> None:
    if not SOURCE_DIRECTORY.exists():
        raise SystemExit(f"Source directory does not exist: {SOURCE_DIRECTORY}")

    client = PhotoApiClient(API_BASE_URL, API_KEY)
    try:
        job_ids = []
        for image_path in iter_image_files(SOURCE_DIRECTORY):
            try:
                job_id = process_file(client, image_path)
            except PhotoApiClientError as exc:
                logger.error("Failed to process %s: %s", image_path, exc)
                continue
            else:
                job_ids.append(job_id)

        if job_ids:
            logger.info("Successfully submitted %d job(s).", len(job_ids))
        else:
            logger.warning("No jobs submitted. Check supported extensions or errors above.")
    finally:
        client.close()


if __name__ == "__main__":
    main()
