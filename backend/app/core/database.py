import json
import threading
from pathlib import Path
from datetime import datetime, timezone

from app.core.config import settings

_lock = threading.Lock()
_db_path = Path(settings.DB_FILE)


def _read_db() -> dict:
    if not _db_path.exists():
        return {}
    with open(_db_path, "r") as f:
        return json.load(f)


def _write_db(data: dict):
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    with open(_db_path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def store_job(job_id: str, filename: str, local_file: str) -> dict:
    with _lock:
        db = _read_db()
        job = {
            "id": job_id,
            "filename": filename,
            "local_file": local_file,
            "status": "queued",
            "results": None,
            "error": None,
            "created_at": datetime.utcnow().isoformat(),
            "completed_at": None,
        }
        db[job_id] = job
        _write_db(db)
        return job


def get_job(job_id: str) -> dict | None:
    with _lock:
        db = _read_db()
        return db.get(job_id)


def update_job(job_id: str, **fields) -> dict | None:
    with _lock:
        db = _read_db()
        job = db.get(job_id)
        if not job:
            return None
        job.update(fields)
        db[job_id] = job
        _write_db(db)
        return job


def parse_dt(dt_str: str) -> datetime:
    dt = datetime.fromisoformat(dt_str)
    if dt.tzinfo is None:
        # assume stored timestamps are UTC
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def purge_old_jobs() -> int:
    now = datetime.now(timezone.utc)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    with _lock:
        db = _read_db()
        to_remove = [
            jid for jid, job in db.items() if parse_dt(job["created_at"]) < today
        ]

        for jid in to_remove:
            del db[jid]

        if to_remove:
            _write_db(db)

        return len(to_remove)


def delete_job(job_id: str) -> bool:
    with _lock:
        db = _read_db()
        if job_id in db:
            del db[job_id]
            _write_db(db)
            return True
        return False
