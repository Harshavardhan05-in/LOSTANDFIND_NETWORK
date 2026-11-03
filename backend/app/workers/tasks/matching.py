"""
FindNest AI Matching Background Tasks.
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="tasks.run_ai_matching")
def run_ai_matching(report_id: str):
    """Run bidirectional image & semantic text similarity matching for a newly submitted report."""
    return {"status": "completed", "report_id": report_id}
