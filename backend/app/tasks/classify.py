import time
import datetime

import structlog

from app.tasks.celery_app import celery
from app.ml.classifier import predict
from app.ml.audio import load_audio
from app.core.storage import get_upload_path, delete_upload
from app.core import database as db

log = structlog.get_logger()


@celery.task(bind=True, max_retries=2, default_retry_delay=5)
def run_classification(self, job_id: str):
    job = db.get_job(job_id)
    if not job:
        log.error("job_not_found", job_id=job_id)
        return

    db.update_job(job_id, status="processing")
    filename = job["filename"]
    local_file = job["local_file"]

    log.info("classification_started", job_id=job_id, filename=filename)
    start = time.monotonic()

    try:
        audio_path = get_upload_path(local_file)
        audio = load_audio(audio_path)

        results = predict(audio, top_k=5)
        elapsed = round((time.monotonic() - start) * 1000)

        db.update_job(
            job_id,
            status="done",
            results=results,
            completed_at=datetime.datetime.utcnow().isoformat(),
        )

        delete_upload(local_file)

        purged = db.purge_old_jobs()
        if purged:
            log.info("old_jobs_purged", count=purged)

        log.info(
            "classification_done",
            job_id=job_id,
            duration_ms=elapsed,
            top_genre=results[0]["genre"] if results else "unknown",
        )

    except Exception as exc:
        log.error("classification_failed", job_id=job_id, error=str(exc))
        db.update_job(job_id, status="failed", error=str(exc))
        delete_upload(local_file)
        raise self.retry(exc=exc)
