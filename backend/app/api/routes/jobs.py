import uuid
import asyncio
from pathlib import Path

from fastapi import APIRouter, Response, UploadFile, File, HTTPException

from app.core.config import settings
from app.core import database as db
from app.core.storage import save_upload
from app.schemas.job import JobCreateResponse, JobResponse
from app.tasks.classify import run_classification

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/", status_code=202, response_model=JobCreateResponse)
async def create_job(
    file: UploadFile = File(...)
):
    if file.size and file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, "File too large")

    ext = Path(file.filename or "unknown").suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(415, f"Unsupported format: {ext}")

    job_id = str(uuid.uuid4())
    s3_key = f"{file.filename or "unknown"}"
    await save_upload(file, file.filename or "unknown")

    await asyncio.to_thread(
        db.store_job,
        job_id=job_id,
        filename=file.filename or "unknown",
        local_file=s3_key,
    )
    run_classification.delay(job_id)

    return JobCreateResponse(job_id=job_id, status="queued")


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    job = await asyncio.to_thread(db.get_job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job

@router.delete("/{job_id}", status_code=204)
async def delete_job(job_id: str):
    await asyncio.to_thread(db.delete_job, job_id)
    return Response(status_code=204)
