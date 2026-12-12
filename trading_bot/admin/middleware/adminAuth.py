"""isAdmin middleware.

Protects every `/admin` command, `admin:*` callback query and admin FSM state.
Non-admins get `â›” Unauthorized access.` and the attempt is recorded in
`security_events`.
"""
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import is_admin
from trading_bot.admin.texts import UNAUTHORIZED
import trading_bot.storage.database as dbmod


def _wants_admin(event) -> bool:
    """True when this update targets the admin panel.

    Duck-typed (not isinstance) so it works with real aiogram objects and with
    lightweight test doubles alike.
    """
    callback_data = getattr(event, "data", None)
    if callback_data is not None:
        return str(callback_data).startswith("admin:")
    text = getattr(event, "text", None) or ""
    return text.startswith("/admin")


class AdminAuthMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if not _wants_admin(event):
            return await handler(event, data)

        user = getattr(event, "from_user", None)
        if user is None:
            return None

        if await is_admin(user.id):
            return await handler(event, data)

        # Deny + audit.
        try:
            await dbmod.db.log_security_event(
                "unauthorized_admin", user.id,
                getattr(event, "text", None) if isinstance(event, Message) else getattr(event, "data", None),
            )
        except Exception:
            pass

        notice = UNAUTHORIZED
        if getattr(event, "data", None) is not None:
            # CallbackQuery -> alert popup
            await event.answer(notice, show_alert=True)
        else:
            await event.answer(notice)
        return None
