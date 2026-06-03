from celery import Celery

from app.config import settings


celery_app = Celery(
    "highlight_worker",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.highlight_task"],
)
celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_always_eager=settings.celery_task_always_eager,
)
