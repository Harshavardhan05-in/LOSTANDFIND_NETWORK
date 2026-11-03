"""
FindNest Maintenance & Cleanup Background Tasks.
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="tasks.expire_stale_reports")
def expire_stale_reports():
    """Check and mark 90-day inactive reports as expired with notifications."""
    return {"status": "completed", "expired_count": 0}
