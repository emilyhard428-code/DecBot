"""Catch-all for unmatched messages. Included last so state handlers win."""
from aiogram import Router
from aiogram.types import Message

router = Router()


@router.message()
async def fallback(message: Message):
    await message.answer(
        "Use /start to open the main menu, or /cancel to abort a prompt."
    )
