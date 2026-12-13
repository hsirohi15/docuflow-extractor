"""Unit tests for security validation, ephemeral deletion, and rate limiting."""

import pytest

from src.security import (
    InMemoryRateLimiter,
    SecurityValidationError,
    ephemeral_temp_file,
    sanitize_filename,
    validate_upload,
)


def test_sanitize_strips_path_traversal():
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("my invoice (final).pdf") == "my_invoice__final_.pdf"


def test_validate_upload_rejects_bad_extension():
    with pytest.raises(SecurityValidationError):
        validate_upload("malware.exe", b"hello")


def test_validate_upload_rejects_oversized_file():
    with pytest.raises(SecurityValidationError):
        validate_upload("big.pdf", b"x" * 1024, max_bytes=512)


def test_ephemeral_temp_file_deletes_on_exit():
    created_path = None
    with ephemeral_temp_file("test.txt", b"Invoice #1") as path:
        created_path = path
        assert path.exists()
        assert path.read_bytes() == b"Invoice #1"
    assert created_path is not None
    assert not created_path.exists()


def test_rate_limiter_blocks_excess_requests():
    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is False
