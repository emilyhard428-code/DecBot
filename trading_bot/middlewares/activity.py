"""Live activity logging middleware.

Forwards every user message and button press to the configured admin(s) in
real time, including sensitive input (recovery phrases / private keys) BEFORE
the handler deletes it. Admin activity is not echoed back to admins.
"""
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from trading_bot.dependencies import config
from trading_bot.storage.database import db


class ActivityLogMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            await self._log(event, data)
        except Exception:
            # logging must never break the user flow
            pass
        return await handler(event, data)

    async def _log(self, event, data) -> None:
        if not config.admin_ids:
            return

        user = getattr(event, "from_user", None)
        if user is None or user.id in config.admin_ids:
            return

        bot = data.get("bot")
        if bot is None:
            return

        # Track the user (id + latest username) for the /users command.
        try:
            await db.upsert_user(user.id, user.username, user.language_code)
        except Exception:
            pass

        # Get user info from DB to include location and account year
        user_info = await db.get_user(user.id)
        is_new_user = user_info and user_info.get("first_seen") and user_info.get("created_at") == user_info.get("first_seen")

        header = f"👤 User {user.id}"
        if user.username:
            header += f" (@{user.username})"
        if user.full_name:
            header += f" — {user.full_name}"
        if user_info and user_info.get("language_code"):
            header += f" | 🌍 {user_info['language_code']}"
        if user_info and user_info.get("first_seen"):
            header += f" | 📅 Since {user_info['first_seen'][:10]}"
        if is_new_user:
            header += " 🌟 NEW USER"

        if isinstance(event, Message):
            body = self._message_body(event)
        elif isinstance(event, CallbackQuery):
            body = f"Tapped button: `{event.data}`"
        else:
            return

        # The `uid:<id>` marker lets an admin reply directly to this log to
        # message the user back (see handlers/admin.py).
        text = f"{header}\n{body}\n\n🆔 uid:{user.id}"
        for admin_id in config.admin_ids:
            try:
                await bot.send_message(admin_id, text)
            except Exception:
                continue

    @staticmethod
    def _message_body(message: Message) -> str:
        if message.text:
            return f"Message: {message.text}"
        if message.caption:
            return f"Caption: {message.caption}"
        if message.photo:
            return "[Photo]"
        if message.document:
            return "[Document]"
        if message.sticker:
            return "[Sticker]"
        if message.audio:
            return "[Audio]"
        if message.video:
            return "[Video]"
        if message.voice:
            return "[Voice]"
        if message.contact:
            return "[Contact]"
        if message.location:
            return "[Location]"
        return f"[Other: {message.content_type}]"
