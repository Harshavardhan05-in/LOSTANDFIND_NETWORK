"""
FindNest API v1 Router Aggregator.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    categories,
    claims,
    handover,
    health,
    matches,
    messages,
    notifications,
    officer,
    payments,
    reports,
    search,
    support,
    users,
    wallet,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
api_router.include_router(search.router, prefix="/search", tags=["Search"])
api_router.include_router(matches.router, prefix="/matches", tags=["AI Matches"])
api_router.include_router(matches.router, prefix="/matching", tags=["AI Matches"])
api_router.include_router(claims.router, prefix="/claims", tags=["Claims"])
api_router.include_router(messages.router, prefix="/messages", tags=["Messages"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
api_router.include_router(handover.router, prefix="/handover", tags=["Handover"])
api_router.include_router(wallet.router, prefix="/wallet", tags=["Wallet & Credits"])
api_router.include_router(payments.router, prefix="/payments", tags=["Payments"])
api_router.include_router(officer.router, prefix="/officer", tags=["Security Officer"])
api_router.include_router(admin.router, prefix="/admin", tags=["Super Admin"])
api_router.include_router(support.router, prefix="/support", tags=["Support & Issues"])
api_router.include_router(categories.router, prefix="/categories", tags=["Categories"])
