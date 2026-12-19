"""FOMO BOT entry point."""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from trading_bot.admin.config_service import config_service
from trading_bot.admin.handlers import router as admin_router
from trading_bot.admin.middleware.adminAuth import AdminAuthMiddleware
from trading_bot.config import load_config
from trading_bot.handlers import (
    ca_detect,
    buy,
    copy_trade,
    fallback,
    help,
    pnl,
    sell,
    settings,
    start,
    wallet,
)
from trading_bot.middlewares.activity import ActivityLogMiddleware
from trading_bot.middlewares.guard import GuardMiddleware
from trading_bot.storage.database import db

config = load_config()
bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Outer middlewares run in registration order, before any handler.
dp.message.middleware(ActivityLogMiddleware())
dp.callback_query.middleware(ActivityLogMiddleware())
dp.message.middleware(GuardMiddleware())
dp.callback_query.middleware(GuardMiddleware())
dp.message.middleware(AdminAuthMiddleware())
dp.callback_query.middleware(AdminAuthMiddleware())

# Admin panel first so /admin and admin:* callbacks win.
dp.include_router(admin_router)

# User-facing bot.
dp.include_router(start.router)
dp.include_router(buy.router)
dp.include_router(sell.router)
dp.include_router(wallet.router)
dp.include_router(copy_trade.router)
dp.include_router(pnl.router)
dp.include_router(settings.router)
dp.include_router(help.router)
dp.include_router(ca_detect.router)
dp.include_router(fallback.router)


async def on_startup() -> None:
    await db.connect()
    await config_service.reload()


async def on_shutdown() -> None:
    await db.close()


async def main() -> None:
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())