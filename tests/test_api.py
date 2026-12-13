"""Integration tests for FastAPI endpoints."""

from fastapi.testclient import TestClient

from src.api import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ephemeral_storage"] is True


def test_extract_sync_endpoint():
    sample = b"""Vendor Alpha
INVOICE
Invoice Number: INV-55
Widget A   1   $100.00   $100.00
Subtotal: $100.00
Tax: $0.00
Grand Total: $100.00
"""
    resp = client.post(
        "/extract",
        files={"file": ("sample.txt", sample, "text/plain")},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["ephemeral_deleted"] is True
    assert payload["data"]["vendor_name"] == "Vendor Alpha"
    assert payload["data"]["total"] == 100.0


def test_extract_rejects_disallowed_extension():
    resp = client.post(
        "/extract",
        files={"file": ("script.sh", b"echo hi", "text/plain")},
    )
    assert resp.status_code == 400


def test_async_job_flow():
    resp = client.post(
        "/jobs",
        files={"file": ("job.txt", b"Vendor Beta\nINVOICE\nTotal: $50.00", "text/plain")},
    )
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    status_resp = client.get(f"/jobs/{job_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] in ("completed", "processing", "pending")
