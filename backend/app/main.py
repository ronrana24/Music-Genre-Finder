from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.storage import ensure_upload_dir
from app.core.metrics import router as metrics_router
from app.api.routes import health, jobs

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("application_startup")
    ensure_upload_dir()
    yield
    log.info("application_shutdown")


app = FastAPI(
    title="Music Genre Classifier",
    description="Upload audio files and get genre classifications using ML",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(jobs.router)
app.include_router(metrics_router)
