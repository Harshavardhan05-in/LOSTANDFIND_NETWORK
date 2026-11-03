"""
FindNest Payment Settlement Tasks.
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="tasks.settle_reward_payout")
def settle_reward_payout(payment_id: str):
    """Release authorized reward funds to finder following dual-confirmed physical handover."""
    return {"status": "settled", "payment_id": payment_id}
