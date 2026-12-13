"""Scalable FastAPI backend with ephemeral file handling, rate limiting, and async job queue."""

import os
import uuid
from typing import Dict

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse

from src.exporter import to_csv_string
from src.llm_extractor import extract_document
from src.models import ExtractionResponse, JobRecord, JobStatus
from src.security import (
    InMemoryRateLimiter,
    SecurityValidationError,
    ephemeral_temp_file,
    validate_upload,
)

app = FastAPI(
    title="DocuFlow Extractor API",
    description=(
        "Ephemeral, zero-cost-default API for extracting structured JSON/CSV from "
        "invoices, receipts, and purchase orders."
    ),
    version="1.0.0",
)

rate_limiter = InMemoryRateLimiter(
    max_requests=int(os.getenv("RATE_LIMIT_PER_MINUTE", "30")),
    window_seconds=60,
)

# In-memory job store for prototype exhibition (swap with Redis/Celery in multi-worker production)
JOBS: Dict[str, JobRecord] = {}


def _enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "local"
    if not rate_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please retry shortly.")


def _process_ephemeral(safe_name: str, content: bytes) -> ExtractionResponse:
    with ephemeral_temp_file(safe_name, content) as temp_path:
        extracted = extract_document(temp_path)
    return ExtractionResponse(
        filename=safe_name,
        ephemeral_deleted=not temp_path.exists(),
        data=extracted,
    )


def _run_background_job(job_id: str, safe_name: str, content: bytes) -> None:
    JOBS[job_id].status = JobStatus.PROCESSING
    try:
        result = _process_ephemeral(safe_name, content)
        JOBS[job_id].status = JobStatus.COMPLETED
        JOBS[job_id].result = result
    except Exception as exc:
        JOBS[job_id].status = JobStatus.FAILED
        JOBS[job_id].error = str(exc)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "mode": "100% Free Local Default",
        "ephemeral_storage": True,
    }


@app.post("/extract", response_model=ExtractionResponse)
async def extract_sync(request: Request, file: UploadFile = File(...)):
    _enforce_rate_limit(request)
    content = await file.read()
    try:
        safe_name = validate_upload(file.filename or "document.txt", content)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _process_ephemeral(safe_name, content)


@app.post("/extract/csv", response_class=PlainTextResponse)
async def extract_csv(request: Request, file: UploadFile = File(...)):
    _enforce_rate_limit(request)
    content = await file.read()
    try:
        safe_name = validate_upload(file.filename or "document.txt", content)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = _process_ephemeral(safe_name, content)
    csv_body = to_csv_string([result])
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )


@app.post("/jobs", response_model=JobRecord, status_code=202)
async def create_extraction_job(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """Queue an extraction job asynchronously so large batches don't block HTTP workers."""
    _enforce_rate_limit(request)
    content = await file.read()
    try:
        safe_name = validate_upload(file.filename or "document.txt", content)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job_id = str(uuid.uuid4())
    record = JobRecord(job_id=job_id, status=JobStatus.PENDING, filename=safe_name)
    JOBS[job_id] = record
    background_tasks.add_task(_run_background_job, job_id, safe_name, content)
    return record


@app.get("/jobs/{job_id}", response_model=JobRecord)
def get_job_status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found.")
    return JOBS[job_id]
