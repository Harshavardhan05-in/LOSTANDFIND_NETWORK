"""
FindNest Celery Worker Application.

Configured with Redis broker for asynchronous AI processing, notifications, and scheduled jobs.
"""

from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "findnest_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.tasks.matching",
        "app.workers.tasks.notifications",
        "app.workers.tasks.cleanup",
        "app.workers.tasks.payments",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max
)
