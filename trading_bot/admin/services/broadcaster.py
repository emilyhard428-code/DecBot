"""Broadcast service: rate-limited mass messaging with delivery reporting."""
import asyncio

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter, TelegramAPIError
from aiogram.types import Message

import trading_bot.storage.database as dbmod

# ~25 messages/second to stay inside Telegram's limits.
SLEEP_BETWEEN = 0.04
MAX_ATTEMPTS = 2


def _audience_filter():
    """Active (non-banned) users."""
    return "SELECT user_id FROM users WHERE COALESCE(banned,0)=0 ORDER BY user_id"


async def recipient_ids() -> list:
    cur = await dbmod.db._conn.execute(_audience_filter())
    rows = await cur.fetchall()
    return [int(r["user_id"]) for r in rows]


async def send_broadcast(bot, admin_id: int, body: str, caption=None,
                         photo=None, progress=None) -> dict:
    """Send `body` to every active user.

    Returns {"sent": int, "failed": int, "total": int}.
    """
    ids = await recipient_ids()
    sent = failed = 0

    for user_id in ids:
        for attempt in range(MAX_ATTEMPTS):
            try:
                if photo is not None:
                    await bot.send_photo(user_id, photo, caption=caption or body)
                else:
                    await bot.send_message(user_id, body)
                sent += 1
                break
            except TelegramRetryAfter as exc:
                # Flood control: wait exactly as long as Telegram asks.
                await asyncio.sleep(exc.retry_after + 1)
                if attempt == MAX_ATTEMPTS - 1:
                    failed += 1
                    await dbmod.db.log_security_event(
                        "rate_limit", admin_id, f"broadcast retry_after={exc.retry_after}"
                    )
            except TelegramForbiddenError:
                # User blocked the bot or deleted their account.
                failed += 1
                break
            except TelegramAPIError:
                failed += 1
                break
            except Exception:
                failed += 1
                break

        if progress is not None:
            progress(sent + failed, len(ids))
        await asyncio.sleep(SLEEP_BETWEEN)

    await dbmod.db.record_broadcast(admin_id, body, f"all active ({len(ids)})", sent, failed)
    return {"sent": sent, "failed": failed, "total": len(ids)}


async def send_test(bot, admin_id: int, body: str, caption=None, photo=None) -> bool:
    try:
        if photo is not None:
            await bot.send_photo(admin_id, photo, caption=caption or body)
        else:
            await bot.send_message(admin_id, body)
        return True
    except Exception:
        return False
