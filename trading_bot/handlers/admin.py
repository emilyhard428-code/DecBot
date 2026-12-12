"""Admin-only commands: list users and message a user."""
import re

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from trading_bot.dependencies import config
from trading_bot.storage.database import db

router = Router()

UID_RE = re.compile(r"uid:(\d+)")


def _is_admin(user_id: int) -> bool:
    return user_id in config.admin_ids


@router.message(Command("users"))
async def cmd_users(message: Message):
    if not _is_admin(message.from_user.id):
        return
    users = await db.list_users()
    if not users:
        await message.answer("No users have interacted with the bot yet.")
        return
    lines = ["👥 Registered users:"]
    for u in users:
        uname = u.get("username") or "—"
        lines.append(f"• `{u['user_id']}` (@{uname})")
    await message.answer("\n".join(lines))


@router.message(Command("send"))
async def cmd_send(message: Message, command: CommandObject):
    if not _is_admin(message.from_user.id):
        return
    args = (command.args or "").strip()
    parts = args.split(maxsplit=1) if args else []
    if len(parts) < 2:
        await message.answer("Usage: /send <user_id> <message>")
        return
    try:
        target_id = int(parts[0])
    except ValueError:
        await message.answer("Invalid user id. Usage: /send <user_id> <message>")
        return
    text = parts[1].strip()
    if not text:
        await message.answer("Message cannot be empty.")
        return
    try:
        await message.bot.send_message(target_id, text)
    except Exception as exc:
        await message.answer(f"❌ Failed to send: {exc}")
        return
    await message.answer(f"✅ Message sent to `{target_id}`.")


@router.message(F.reply_to_message)
async def reply_to_activity(message: Message):
    """Reply to an activity log to message that user directly."""
    if not _is_admin(message.from_user.id):
        return

    replied = message.reply_to_message
    match = UID_RE.search(replied.text or replied.caption or "")
    if not match:
        # Not an activity log — let the other handlers deal with it.
        return

    target_id = int(match.group(1))
    text = (message.text or message.caption or "").strip()
    if not text:
        await message.answer("Send some text to forward to the user.")
        return

    try:
        await message.bot.send_message(target_id, text)
    except Exception as exc:
        await message.answer(f"❌ Failed to send: {exc}")
        return
    await message.answer(f"✅ Message sent to `{target_id}`.")
