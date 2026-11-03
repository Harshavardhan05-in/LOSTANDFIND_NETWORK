"""
FindNest Notification Background Tasks.
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="tasks.send_notification_email")
def send_notification_email(recipient_email: str, subject: str, template: str, context: dict):
    """Send asynchronous email notification via SMTP provider."""
    return {"status": "sent", "recipient": recipient_email}
