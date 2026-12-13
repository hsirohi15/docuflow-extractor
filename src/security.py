"""Security, privacy-by-design (ephemeral file handling), and rate limiting utilities."""

import os
import re
import time
import tempfile
from collections import defaultdict, deque
from contextlib import contextmanager
from pathlib import Path
from typing import Deque, Dict, Iterator

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".png", ".jpg", ".jpeg"}
DEFAULT_MAX_FILE_SIZE_BYTES = int(os.getenv("MAX_FILE_SIZE_MB", "5")) * 1024 * 1024


class SecurityValidationError(ValueError):
    """Raised when an uploaded file fails safety, size, or format checks."""


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from a filename."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    if not cleaned:
        return "document.txt"
    return cleaned


def validate_upload(filename: str, content: bytes, max_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES) -> str:
    """Validate file extension and size to prevent abuse and surprise API costs."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise SecurityValidationError(
            f"Unsupported file extension '{ext}'. Allowed types: {allowed}."
        )

    if not content:
        raise SecurityValidationError("Uploaded file is empty.")

    if len(content) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise SecurityValidationError(
            f"File exceeds maximum allowed size of {max_mb:.1f} MB."
        )

    return safe_name


@contextmanager
def ephemeral_temp_file(filename: str, content: bytes) -> Iterator[Path]:
    """Write uploaded bytes to a temporary file and guarantee deletion on exit."""
    safe_name = sanitize_filename(filename)
    suffix = Path(safe_name).suffix.lower()
    fd, raw_path = tempfile.mkstemp(prefix="docuflow_", suffix=suffix)
    temp_path = Path(raw_path)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        yield temp_path
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter per client IP to protect free-tier usage."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        bucket = self._hits[client_key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True
