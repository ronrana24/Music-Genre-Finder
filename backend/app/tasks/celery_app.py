from celery import Celery
from app.core.config import settings

connection_link = f"rediss://default:{settings.REDIS_TOKEN}@{settings.REDIS_HOST}:{settings.REDIS_PORT}?ssl_cert_reqs=required"

celery = Celery(
    "music_classifier",
    broker=connection_link,
    backend=connection_link,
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
    result_expires=3600,
)

celery.autodiscover_tasks(["app.tasks"])
