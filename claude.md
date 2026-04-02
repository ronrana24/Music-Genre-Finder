# Music Genre Classifier — Production Build Guide

> **Intended audience**: Engineering team leads and developers.  
> **Goal**: Build a production-grade music genre classification service that accepts audio file uploads and returns accurate genre tags using a state-of-the-art ML model.  
> **Honest expectation**: No classifier is 100% accurate. This guide targets ~85–92% accuracy on mainstream genres and ~70–80% on niche/fusion genres — which is meaningfully better than most free tools.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Tech Stack Decisions](#2-tech-stack-decisions)
3. [Phase 1 — Repository & Project Structure](#3-phase-1--repository--project-structure)
4. [Phase 2 — ML Model & Audio Pipeline](#4-phase-2--ml-model--audio-pipeline)
5. [Phase 3 — Backend API](#5-phase-3--backend-api)
6. [Phase 4 — Async Job Queue](#6-phase-4--async-job-queue)
7. [Phase 5 — Storage Layer](#7-phase-5--storage-layer)
8. [Phase 6 — Frontend](#8-phase-6--frontend)
9. [Phase 7 — Containerization](#9-phase-7--containerization)
10. [Phase 8 — CI/CD](#10-phase-8--cicd)
11. [Phase 9 — Observability](#11-phase-9--observability)
12. [Phase 10 — Deployment](#12-phase-10--deployment)
13. [Known Limitations (Be Honest With Your Team)](#13-known-limitations)
14. [Estimated Timeline](#14-estimated-timeline)

---

## 1. Architecture Overview

```
User uploads MP3/WAV
        │
        ▼
[Next.js Frontend]
        │  HTTP multipart upload
        ▼
[FastAPI Gateway]  ──────────────────────────────────────┐
   • Validates file                                       │
   • Stores raw audio → S3/MinIO                          │
   • Creates job record in PostgreSQL                     │
   • Pushes job ID to Redis queue                         │
        │                                                 │
        ▼ (async — returns job_id immediately)            │
[Celery Worker(s)]                                        │
   • Pulls job from Redis                                 │
   • Downloads audio from S3                             │
   • Runs MAEST model inference                           │
   • Writes results to PostgreSQL                         │
   • Updates job status                                   │
        │                                                 │
        ▼                                                 │
[PostgreSQL]  ◄───────────────────────────────────────────┘
        │
        ▼
[FastAPI] ← frontend polls GET /jobs/{id} → returns results
```

**Why async?** Audio inference takes 2–15 seconds per file on CPU. Async queue prevents request timeouts, allows horizontal worker scaling, and makes the system resilient to spikes.

---

## 2. Tech Stack Decisions

| Layer | Tool | Why | Honest caveat |
|---|---|---|---|
| ML Model | `mtg-upf/discogs-maest-30s-pw-129e` | Trained on 400k+ tracks, 400+ genre labels, best open-source option | ~350MB model, slow on CPU |
| Audio processing | `librosa` + `ffmpeg` | Industry standard, handles all formats | ffmpeg must be installed on the server |
| ML serving | `torch` + `transformers` inside Celery worker | Simple, no extra infra | Can't hot-swap model without restart |
| Backend | `FastAPI` (Python 3.11+) | Async, fast, auto-docs, stays in Python ecosystem | Not ideal if team is Node-heavy |
| Job queue | `Celery` + `Redis` | Battle-tested, easy retry logic, good monitoring | Redis is one more service to manage |
| Database | `PostgreSQL` | Stores job state, results, file metadata | Overkill for very small libraries — acceptable either way |
| File storage | `MinIO` (local) / `AWS S3` (prod) | S3-compatible API, same code works in both environments | MinIO needs disk provisioning |
| Frontend | `Next.js 14` (App Router) | React ecosystem, SSR, easy deployment on Vercel | Adds Node.js to your stack |
| Containerization | `Docker` + `Docker Compose` | Reproducible environments | Need to manage GPU passthrough if using CUDA |
| CI/CD | `GitHub Actions` | Free for public repos, integrates with everything | Slow on first run if Docker layers aren't cached |
| Monitoring | `Sentry` (errors) + `Prometheus` + `Grafana` (metrics) | Sentry is dead-simple to integrate; Prometheus is standard | Grafana setup takes half a day |
| Secrets | `python-dotenv` (local), AWS Secrets Manager / Doppler (prod) | Never hardcode secrets | |

---

## 3. Phase 1 — Repository & Project Structure

### 3.1 Monorepo layout

```
music-genre-classifier/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── routes/
│   │   │   │   ├── jobs.py         # POST /jobs, GET /jobs/{id}
│   │   │   │   └── health.py       # GET /health
│   │   ├── core/
│   │   │   ├── config.py           # Pydantic Settings
│   │   │   ├── database.py         # SQLAlchemy async engine
│   │   │   └── storage.py          # S3/MinIO client
│   │   ├── models/
│   │   │   └── job.py              # SQLAlchemy ORM model
│   │   ├── schemas/
│   │   │   └── job.py              # Pydantic request/response schemas
│   │   ├── tasks/
│   │   │   ├── celery_app.py       # Celery instance
│   │   │   └── classify.py         # The classification task
│   │   ├── ml/
│   │   │   ├── classifier.py       # MAEST model wrapper
│   │   │   └── audio.py            # Audio loading & chunking
│   │   └── main.py
│   ├── migrations/                 # Alembic migrations
│   ├── tests/
│   ├── Dockerfile
│   ├── Dockerfile.worker
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── page.tsx                # Upload UI
│   │   └── jobs/[id]/page.tsx      # Results page
│   ├── components/
│   ├── lib/
│   │   └── api.ts                  # API client
│   └── package.json
├── infra/
│   ├── docker-compose.yml          # Local dev
│   ├── docker-compose.prod.yml
│   └── nginx.conf
├── .github/
│   └── workflows/
│       ├── test.yml
│       └── deploy.yml
└── README.md
```

### 3.2 First steps for your team

```bash
# 1. Initialize git
git init && git checkout -b main

# 2. Set up pre-commit hooks (enforce code quality from day 1)
pip install pre-commit
# Add .pre-commit-config.yaml with: black, isort, flake8, mypy

# 3. Set up Python env
python -m venv venv && source venv/bin/activate
pip install -r backend/requirements.txt
```

---

## 4. Phase 2 — ML Model & Audio Pipeline

**This is the most important phase. Get it right before building anything around it.**

### 4.1 Model wrapper (`backend/app/ml/classifier.py`)

Key design decisions:
- Load the model **once** at worker startup, not per request. Cold-loading takes 5–8 seconds.
- Use `torch.no_grad()` and set model to `eval()` mode always.
- Run inference on CUDA if available, fallback to CPU gracefully.
- Chunk audio into 30-second windows (what the model was trained on). For long tracks, average logits across chunks — do not just use the first chunk.
- Use `sigmoid` (not `softmax`) for this model — it's a multi-label classifier, meaning a track can be "Rock" AND "Blues" simultaneously.

```python
# backend/app/ml/classifier.py

import torch
import numpy as np
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
from functools import lru_cache

MODEL_ID = "mtg-upf/discogs-maest-30s-pw-129e"
SAMPLE_RATE = 16_000
CHUNK_SECONDS = 30

@lru_cache(maxsize=1)
def load_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    extractor = AutoFeatureExtractor.from_pretrained(MODEL_ID)
    model = AutoModelForAudioClassification.from_pretrained(MODEL_ID)
    model.to(device).eval()
    return extractor, model, device

def predict(audio: np.ndarray, top_k: int = 5) -> list[dict]:
    extractor, model, device = load_model()
    chunk_size = SAMPLE_RATE * CHUNK_SECONDS
    chunks = _chunk_audio(audio, chunk_size)
    all_logits = []

    for chunk in chunks:
        inputs = extractor(chunk, sampling_rate=SAMPLE_RATE, return_tensors="pt").to(device)
        with torch.no_grad():
            logits = model(**inputs).logits
        all_logits.append(logits.cpu())

    avg_logits = torch.stack(all_logits).mean(dim=0)
    probs = torch.sigmoid(avg_logits).squeeze()
    top = probs.topk(top_k)

    return [
        {
            "genre": model.config.id2label[idx.item()],
            "confidence": round(probs[idx].item() * 100, 2)
        }
        for idx in top.indices
    ]

def _chunk_audio(audio: np.ndarray, chunk_size: int) -> list[np.ndarray]:
    if len(audio) < chunk_size:
        return [np.pad(audio, (0, chunk_size - len(audio)))]
    return [audio[i:i+chunk_size] for i in range(0, len(audio) - chunk_size + 1, chunk_size)]
```

### 4.2 Audio loading (`backend/app/ml/audio.py`)

Always run `ffmpeg` as a preprocessing step before librosa. This handles corrupt headers, VBR MP3s, AAC, FLAC, OGG — everything. Install `ffmpeg` on your Docker image.

```python
import librosa
import subprocess
import tempfile
import os

SUPPORTED_FORMATS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}

def load_audio(file_path: str, target_sr: int = 16_000):
    """Normalize any audio format to mono float32 numpy array at target_sr."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        # ffmpeg handles format quirks better than librosa alone
        subprocess.run([
            "ffmpeg", "-y", "-i", file_path,
            "-ar", str(target_sr), "-ac", "1",
            "-f", "wav", tmp_path
        ], check=True, capture_output=True)

        audio, _ = librosa.load(tmp_path, sr=target_sr, mono=True)
        return audio
    finally:
        os.unlink(tmp_path)
```

### 4.3 Model caching in production

Cache the downloaded model weights in your Docker image or an EFS volume. Do **not** re-download on every container start. Add this to your Dockerfile:

```dockerfile
# Pre-bake model weights into the image at build time
RUN python -c "from transformers import AutoFeatureExtractor, AutoModelForAudioClassification; \
    AutoFeatureExtractor.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e'); \
    AutoModelForAudioClassification.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e')"
```

This adds ~350MB to your image but eliminates cold-start download delays.

---

## 5. Phase 3 — Backend API

### 5.1 Setup

```bash
pip install fastapi uvicorn[standard] sqlalchemy[asyncio] asyncpg \
            alembic pydantic-settings boto3 python-multipart aiofiles
```

### 5.2 Configuration (`backend/app/core/config.py`)

Use Pydantic Settings. Never hardcode values.

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    S3_BUCKET: str
    S3_ENDPOINT_URL: str | None = None  # None = use real AWS, set for MinIO
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_EXTENSIONS: set[str] = {".mp3", ".wav", ".flac", ".ogg", ".m4a"}

    class Config:
        env_file = ".env"

settings = Settings()
```

### 5.3 Job endpoints (`backend/app/api/routes/jobs.py`)

The API is deliberately simple. Upload → get a job ID → poll for status.

```python
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from app.tasks.classify import run_classification
from app.core.storage import upload_to_s3
from app.models.job import Job, JobStatus
from app.core.database import get_db
import uuid

router = APIRouter(prefix="/jobs", tags=["jobs"])

@router.post("/", status_code=202)
async def create_job(file: UploadFile = File(...), db=Depends(get_db)):
    # Validate
    if file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, "File too large")
    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(415, f"Unsupported format: {ext}")

    # Store file
    job_id = str(uuid.uuid4())
    s3_key = f"uploads/{job_id}{ext}"
    await upload_to_s3(file, s3_key)

    # Create job record
    job = Job(id=job_id, s3_key=s3_key, status=JobStatus.QUEUED, filename=file.filename)
    db.add(job)
    await db.commit()

    # Dispatch async task
    run_classification.delay(job_id)

    return {"job_id": job_id, "status": "queued"}

@router.get("/{job_id}")
async def get_job(job_id: str, db=Depends(get_db)):
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(404)
    return job
```

### 5.4 Database model (`backend/app/models/job.py`)

```python
from sqlalchemy import Column, String, Float, JSON, DateTime, Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase
import enum, datetime

class JobStatus(str, enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"

class Job(Base):
    __tablename__ = "jobs"
    id = Column(String, primary_key=True)
    filename = Column(String, nullable=False)
    s3_key = Column(String, nullable=False)
    status = Column(SAEnum(JobStatus), default=JobStatus.QUEUED)
    results = Column(JSON, nullable=True)      # [{genre, confidence}]
    error = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
```

Run migrations with Alembic:

```bash
alembic init migrations
alembic revision --autogenerate -m "create jobs table"
alembic upgrade head
```

---

## 6. Phase 4 — Async Job Queue

### 6.1 Celery setup (`backend/app/tasks/celery_app.py`)

```python
from celery import Celery
from app.core.config import settings

celery = Celery(
    "music_classifier",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,           # Re-queue on worker crash
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,  # Important: audio tasks are slow, don't prefetch
    task_time_limit=120,           # Kill task after 2 min (safety net)
    task_soft_time_limit=90,
)
```

### 6.2 Classification task (`backend/app/tasks/classify.py`)

```python
from app.tasks.celery_app import celery
from app.ml.classifier import predict
from app.ml.audio import load_audio
from app.core.storage import download_from_s3
import tempfile, os, datetime

@celery.task(bind=True, max_retries=2, default_retry_delay=5)
def run_classification(self, job_id: str):
    from app.core.database import SyncSession  # use sync session in Celery tasks
    from app.models.job import Job, JobStatus

    with SyncSession() as db:
        job = db.get(Job, job_id)
        job.status = JobStatus.PROCESSING
        db.commit()

    try:
        with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as tmp:
            download_from_s3(job.s3_key, tmp.name)
            audio = load_audio(tmp.name)
            os.unlink(tmp.name)

        results = predict(audio, top_k=5)

        with SyncSession() as db:
            job = db.get(Job, job_id)
            job.status = JobStatus.DONE
            job.results = results
            job.completed_at = datetime.datetime.utcnow()
            db.commit()

    except Exception as exc:
        with SyncSession() as db:
            job = db.get(Job, job_id)
            job.status = JobStatus.FAILED
            job.error = str(exc)
            db.commit()
        raise self.retry(exc=exc)
```

---

## 7. Phase 5 — Storage Layer

Use MinIO locally and AWS S3 in production. The boto3 code is identical — only the endpoint URL changes.

```python
# backend/app/core/storage.py
import boto3
from app.core.config import settings

def _client():
    kwargs = dict(
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    if settings.S3_ENDPOINT_URL:  # MinIO
        kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL
    return boto3.client("s3", **kwargs)

async def upload_to_s3(file: UploadFile, key: str):
    content = await file.read()
    _client().put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content)

def download_from_s3(key: str, local_path: str):
    _client().download_file(settings.S3_BUCKET, key, local_path)
```

**File retention policy**: Set an S3 lifecycle rule to delete raw audio uploads after 7 days. You only need the results, not the audio forever.

---

## 8. Phase 6 — Frontend

### 8.1 Setup

```bash
npx create-next-app@latest frontend --typescript --tailwind --app
cd frontend
npm install axios
```

### 8.2 Upload flow

Build three states: **idle** (drop zone), **processing** (polling with spinner), **done** (results). Use polling, not WebSocket — it's simpler and sufficient. Poll `GET /jobs/{id}` every 2 seconds until status is `done` or `failed`.

```typescript
// frontend/lib/api.ts
const API = process.env.NEXT_PUBLIC_API_URL;

export async function uploadFile(file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await axios.post(`${API}/jobs/`, form);
  return res.data.job_id as string;
}

export async function pollJob(jobId: string, onResult: (job: any) => void) {
  const interval = setInterval(async () => {
    const res = await axios.get(`${API}/jobs/${jobId}`);
    const job = res.data;
    if (job.status === "done" || job.status === "failed") {
      clearInterval(interval);
      onResult(job);
    }
  }, 2000);
}
```

### 8.3 What to show in results

Display the top 5 genres with confidence bars. Show `genre_1` prominently. Show a caveat for low-confidence results (below 40%) — "Uncertain classification" — this builds user trust rather than showing a wrong confident answer.

---

## 9. Phase 7 — Containerization

### 9.1 `docker-compose.yml` (local dev)

```yaml
version: "3.9"
services:
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports: ["8000:8000"]
    env_file: .env
    depends_on: [postgres, redis, minio]

  worker:
    build:
      context: ./backend
      dockerfile: Dockerfile.worker
    command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2
    env_file: .env
    depends_on: [postgres, redis, minio]

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: musicdb
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
    volumes: ["pgdata:/var/lib/postgresql/data"]

  redis:
    image: redis:7-alpine

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    ports: ["9000:9000", "9001:9001"]
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes: ["miniodata:/data"]

volumes:
  pgdata:
  miniodata:
```

### 9.2 `Dockerfile` (API)

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake model weights into image (saves download time on startup)
RUN python -c "from transformers import AutoFeatureExtractor, AutoModelForAudioClassification; \
    AutoFeatureExtractor.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e'); \
    AutoModelForAudioClassification.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e')"

COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 10. Phase 8 — CI/CD

Use GitHub Actions. Two workflows:

**`test.yml`** — runs on every PR:
- `black --check` + `isort --check` (formatting)
- `mypy` (type checking)
- `pytest` with a small test audio file committed to the repo
- `docker build` smoke test (catches dependency issues)

**`deploy.yml`** — runs on merge to `main`:
- Build and push Docker image to ECR (or Docker Hub)
- SSH into server and `docker compose pull && docker compose up -d`

Minimum tests to write before shipping:
- `test_audio_loading`: Load a known WAV file, check output shape and sample rate
- `test_model_predict`: Run inference on a 30s clip, check response has `genre` and `confidence` keys
- `test_api_upload`: POST a file to `/jobs/`, check 202 + `job_id` in response
- `test_invalid_format`: POST a `.txt` file, check 415 response
- `test_file_too_large`: POST oversized file, check 413

---

## 11. Phase 9 — Observability

### 11.1 Error tracking — Sentry (set up first, takes 15 minutes)

```python
import sentry_sdk
sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
```

Add this to both `main.py` (FastAPI) and `celery_app.py`. Sentry captures unhandled exceptions automatically.

### 11.2 Structured logging

Use `structlog` over plain `print()` and `logging`. Every log line should include `job_id`, `filename`, `duration_ms`.

```python
import structlog
log = structlog.get_logger()

log.info("classification_started", job_id=job_id, filename=filename)
log.info("classification_done", job_id=job_id, duration_ms=elapsed, top_genre=results[0]["genre"])
log.error("classification_failed", job_id=job_id, error=str(exc))
```

### 11.3 Metrics (optional but recommended)

Track these with Prometheus + Grafana or Datadog:
- `jobs_queued_total` — counter
- `jobs_completed_total` — counter, labelled by status (done/failed)
- `inference_duration_seconds` — histogram
- `queue_depth` — gauge (from Redis)

---

## 12. Phase 10 — Deployment

### Recommended: AWS

| Component | AWS Service |
|---|---|
| API + Worker | EC2 (g4dn.xlarge for GPU) or ECS Fargate |
| PostgreSQL | RDS PostgreSQL |
| Redis | ElastiCache Redis |
| File storage | S3 |
| Load balancer | ALB |
| SSL | ACM + ALB |
| Secrets | AWS Secrets Manager |

**GPU vs CPU**: On `g4dn.xlarge` (1x T4 GPU, ~$0.52/hr), inference runs at ~0.5s/track. On `t3.xlarge` (CPU only), expect 8–15s/track. For a personal library classifier, CPU is fine. For a product serving many users, GPU is necessary.

### Simpler alternative: Railway or Render

If you want to ship fast without managing infra, Railway supports Docker Compose deployments directly. You can be live in an hour. Downside: no GPU, more expensive per compute unit at scale.

### NGINX config (in front of FastAPI)

```nginx
client_max_body_size 55M;   # Must match MAX_FILE_SIZE_MB + buffer

location /api/ {
    proxy_pass http://api:8000/;
    proxy_read_timeout 30s;  # API returns immediately (async), no long timeouts needed
}
```

---

## 13. Known Limitations

Be honest with your team about these from day one:

**Accuracy limitations**:
- Fusion genres (e.g., Jazz-Funk, Post-Bop, Latin Soul) will be misclassified ~20–30% of the time
- Very short tracks (under 15s) have lower accuracy
- Live recordings, DJ mixes, and mashups are harder to classify correctly
- The model was trained on studio recordings; heavy distortion or lo-fi recordings may confuse it

**Operational limitations**:
- CPU inference is slow — 8–15s per track. Set user expectations or enforce a queue limit
- Model weights are 350MB. Docker image will be ~2GB. Budget for this in ECR storage and pull times
- If you run multiple workers simultaneously and share one GPU, they will contend for VRAM — use CUDA streams or restrict to one GPU worker at a time

**Things this guide does NOT cover** (out of scope but you should know):
- Model fine-tuning on your own data (would improve accuracy for your specific library)
- Real-time mic classification (different architecture — streaming inference with PyTorch streaming API)
- Spotify/YouTube URL support (requires `yt-dlp` and copyright considerations)
- User accounts and authentication (add `fastapi-users` if needed)

---

## 14. Estimated Timeline

| Phase | Complexity | Estimated time (2 devs) |
|---|---|---|
| Phase 1 — Repo setup | Low | 0.5 days |
| Phase 2 — ML pipeline | High | 2–3 days |
| Phase 3 — Backend API | Medium | 2 days |
| Phase 4 — Job queue | Medium | 1 day |
| Phase 5 — Storage | Low | 0.5 days |
| Phase 6 — Frontend | Medium | 2 days |
| Phase 7 — Docker | Medium | 1 day |
| Phase 8 — CI/CD | Medium | 1 day |
| Phase 9 — Observability | Low | 0.5 days |
| Phase 10 — Deployment | High (first time) | 2 days |
| **Total** | | **~13–14 working days** |

This assumes the team is comfortable with Python and Docker. If this is the first time working with Celery or ML model serving, add 2–3 days buffer.

---

*Guide version: 1.0 — Last updated: March 2026*