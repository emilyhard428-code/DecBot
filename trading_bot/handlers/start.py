"""/start, /cancel, main menu and global 'back to main'."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import is_admin
from trading_bot.keyboards import CB_BACK_MAIN, buildAdminMenu, main_menu_kb
from trading_bot.storage.database import db
from trading_bot.texts import CANCELED, welcome_text

router = Router()


async def _menu_kb(user_id: int):
    if await is_admin(user_id):
        return buildAdminMenu()
    return main_menu_kb(False)

async def _welcome_text(user_id: int, username: str = None) -> str:
    if await is_admin(user_id):
        name = username or "Admin"
        return f"👋 Welcome {name}"
    return welcome_text(username)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await db.get_or_create_user(message.from_user.id)
    await db.upsert_user(message.from_user.id, message.from_user.username, message.from_user.language_code)
    username = message.from_user.username or message.from_user.first_name or "Admin"
    await message.answer(await _welcome_text(message.from_user.id, username), reply_markup=await _menu_kb(message.from_user.id))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(CANCELED, reply_markup=await _menu_kb(message.from_user.id))


@router.callback_query(F.data == CB_BACK_MAIN)
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(
        await _welcome_text(callback.from_user.id, callback.from_user.username or callback.from_user.first_name or "Admin"),
        reply_markup=await _menu_kb(callback.from_user.id)
    )
