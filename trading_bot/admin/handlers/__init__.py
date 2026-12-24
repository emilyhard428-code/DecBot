"""Admin panel routers, aggregated in registration order."""
from aiogram import Router

from trading_bot.admin.handlers import (
    analytics,
    broadcast,
    config,
    message_user,
    dashboard,
    fees,
    security,
    users,
)

router = Router(name="admin")

# Order matters: dashboard first (handles /admin + back/refresh/close),
# then feature screens.
router.include_router(dashboard.router)
router.include_router(message_user.router)
router.include_router(users.router)
router.include_router(fees.router)
router.include_router(broadcast.router)
router.include_router(config.router)
router.include_router(analytics.router)
router.include_router(security.router)
