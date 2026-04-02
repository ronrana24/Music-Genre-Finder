from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import APIRouter
from fastapi.responses import Response

router = APIRouter(tags=["metrics"])

JOBS_QUEUED = Counter("jobs_queued_total", "Total jobs queued")
JOBS_COMPLETED = Counter("jobs_completed_total", "Total jobs completed", ["status"])
INFERENCE_DURATION = Histogram(
    "inference_duration_seconds",
    "Time spent on ML inference",
    buckets=[0.5, 1, 2, 5, 10, 15, 30, 60],
)
QUEUE_DEPTH = Gauge("queue_depth", "Current queue depth")


@router.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
