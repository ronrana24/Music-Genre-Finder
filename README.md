# Music Genre Classifier

A production-grade music genre classification service that accepts audio file uploads and returns accurate genre tags using the [MAEST](https://huggingface.co/mtg-upf/discogs-maest-30s-pw-129e) ML model, trained on 400K+ tracks across 400+ genre labels.

## Architecture

```
User uploads MP3/WAV → [Next.js Frontend] → [FastAPI Gateway] → [Celery Worker] → [PostgreSQL]
                                                  ↕                    ↕
                                              [Redis Queue]      [S3/MinIO Storage]
```

- **Frontend**: Next.js 14 with Tailwind CSS — drag & drop upload, real-time polling
- **API**: FastAPI — file validation, job creation, async dispatch
- **Worker**: Celery — downloads audio, runs MAEST model inference, stores results
- **Database**: PostgreSQL — job state and classification results
- **Storage**: MinIO (local) / AWS S3 (prod) — raw audio files
- **Queue**: Redis — job queue broker

## Quick Start (Docker)

```bash
# 1. Clone and configure
cp .env.example .env

# 2. Start all services
cd infra
docker compose up --build

# 3. Open the app
# Frontend: http://localhost:3000
# API docs: http://localhost:8000/docs
# MinIO console: http://localhost:9001 (minioadmin/minioadmin)
```

## Local Development (without Docker)

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv && source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install ffmpeg (macOS)
brew install ffmpeg

# Start PostgreSQL and Redis locally, then:
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

In a separate terminal, start the Celery worker:

```bash
cd backend
celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## API Endpoints


| Method | Endpoint         | Description                         |
| ------ | ---------------- | ----------------------------------- |
| `POST` | `/jobs/`         | Upload audio file, returns `job_id` |
| `GET`  | `/jobs/{job_id}` | Get job status and results          |
| `GET`  | `/health`        | Health check                        |
| `GET`  | `/metrics`       | Prometheus metrics                  |
| `GET`  | `/docs`          | Interactive API documentation       |


## Supported Formats

MP3, WAV, FLAC, OGG, M4A — up to 50MB per file.

## Accuracy

- ~85–92% on mainstream genres (Rock, Pop, Electronic, Hip-Hop, Jazz, Classical)
- ~70–80% on niche/fusion genres (Jazz-Funk, Post-Bop, Latin Soul)
- Lower accuracy on tracks under 15 seconds or live recordings

## Environment Variables

See `.env.example` for all configuration options. Key variables:


| Variable           | Description                 | Default                    |
| ------------------ | --------------------------- | -------------------------- |
| `DATABASE_URL`     | Async PostgreSQL connection | Required                   |
| `REDIS_URL`        | Redis broker URL            | `redis://localhost:6379/0` |
| `S3_BUCKET`        | Storage bucket name         | `music-uploads`            |
| `S3_ENDPOINT_URL`  | MinIO URL (omit for AWS S3) | `None`                     |
| `SENTRY_DSN`       | Sentry error tracking       | `None`                     |
| `MAX_FILE_SIZE_MB` | Upload size limit           | `50`                       |


## Running Tests

```bash
cd backend
pytest tests/ -v
```

## Tech Stack


| Layer            | Technology                        |
| ---------------- | --------------------------------- |
| ML Model         | MAEST (discogs-maest-30s-pw-129e) |
| Audio Processing | librosa + ffmpeg                  |
| Backend          | FastAPI + SQLAlchemy              |
| Job Queue        | Celery + Redis                    |
| Database         | PostgreSQL                        |
| Storage          | MinIO / AWS S3                    |
| Frontend         | Next.js 14 + Tailwind CSS         |
| Observability    | Sentry + structlog + Prometheus   |
| CI/CD            | GitHub Actions                    |


