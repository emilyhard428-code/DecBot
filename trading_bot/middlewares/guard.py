"""User-bot guard middleware.

Intercepts trading actions when the admin panel has:
  â€¢ enabled Maintenance Mode          -> ðŸ› ï¸ maintenance notice
  â€¢ disabled a chain (Solana / EVM)   -> â›” chain disabled
  â€¢ disabled Copy Trading             -> â›” copy trading disabled

Also blocks banned users and applies a simple per-user rate limit (logged as a
`rate_limit` security event so it shows up on the Security screen).

Wallet / PnL / Settings / Help keep working during maintenance.
"""
import time
from collections import defaultdict, deque

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.config_service import config_service
from trading_bot.admin.texts import (
    BANNED_NOTICE,
    CHAIN_DISABLED,
    COPY_DISABLED,
    MAINTENANCE_NOTICE,
)
import trading_bot.storage.database as dbmod

# --- rate limiting ---------------------------------------------------------
RATE_LIMIT_MESSAGES = 20      # messages â€¦
RATE_LIMIT_WINDOW = 60.0      # â€¦ per this many seconds
RATE_LIMIT_NOTICE = "â³ You're sending messages too quickly. Please slow down."

_hits: dict = defaultdict(deque)

# callback prefixes that start/continue a trade
TRADE_PREFIXES = ("main:buy", "main:sell", "main:copy", "buy:", "sell:", "copy:")
TRADE_STATES = ("BuyStates:", "SellStates:", "CopyTradeStates:")


def _is_trade(callback_data: str = "", raw_state: str = "") -> bool:
    if callback_data and callback_data.startswith(TRADE_PREFIXES):
        return True
    if raw_state and raw_state.startswith(TRADE_STATES):
        return True
    return False


def _rate_limited(user_id: int) -> bool:
    now = time.monotonic()
    bucket = _hits[user_id]
    while bucket and now - bucket[0] > RATE_LIMIT_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_MESSAGES:
        return True
    bucket.append(now)
    return False


def reset_rate_limits() -> None:
    _hits.clear()


class GuardMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)

        # Admins are never gated.
        from trading_bot.admin.access import is_admin
        if await is_admin(user.id):
            return await handler(event, data)

        # 1) Banned users are fully blocked.
        if await dbmod.db.is_banned(user.id):
            await self._reply(event, BANNED_NOTICE)
            return None

        # 2) Rate limiting (applies to every update).
        if _rate_limited(user.id):
            try:
                await dbmod.db.log_security_event(
                    "rate_limit", user.id, f">{RATE_LIMIT_MESSAGES} msgs/{int(RATE_LIMIT_WINDOW)}s"
                )
            except Exception:
                pass
            await self._reply(event, RATE_LIMIT_NOTICE)
            return None

        # 3) Trading gates.
        callback_data = str(getattr(event, "data", "") or "")
        raw_state = data.get("raw_state") or ""
        if _is_trade(callback_data, str(raw_state or "")):
            block = await self._trade_block_reason(user.id, callback_data)
            if block:
                await self._reply(event, block)
                return None

        return await handler(event, data)

    async def _trade_block_reason(self, user_id: int, callback_data: str) -> str:
        if await config_service.maintenance():
            return MAINTENANCE_NOTICE
        if not await config_service.trading_enabled():
            return MAINTENANCE_NOTICE

        chain = None
        if "solana" in callback_data:
            chain = "solana"
        elif "evm" in callback_data:
            chain = "evm"

        if chain and not await config_service.chain_enabled(chain):
            return CHAIN_DISABLED.format(chain=chain.capitalize())

        if callback_data.startswith("main:copy") or callback_data.startswith("copy:"):
            if not await config_service.copy_enabled():
                return COPY_DISABLED
            if await dbmod.db.is_copy_paused(user_id):
                return COPY_DISABLED
        return None

    @staticmethod
    async def _reply(event, text: str) -> None:
        try:
            if getattr(event, "data", None) is not None:
                # CallbackQuery -> alert popup
                await event.answer(text, show_alert=True)
            else:
                await event.answer(text)
        except Exception:
            pass


async def check_amount(chain: str, amount: float):
    """Return an error string when `amount` is outside the configured limits."""
    minimum, maximum = await config_service.limits(chain)
    currency = "SOL" if chain == "solana" else "ETH"
    if amount < minimum:
        return f"âš ï¸ Minimum trade is `{minimum:g} {currency}`."
    if amount > maximum:
        return f"âš ï¸ Maximum trade is `{maximum:g} {currency}`."
    return None
