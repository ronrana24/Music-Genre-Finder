from celery import Celery
from app.core.config import settings

celery = Celery(
    "music_classifier",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.classify"],
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=120,
    task_soft_time_limit=90,
)

celery.autodiscover_tasks(["app.tasks"])
