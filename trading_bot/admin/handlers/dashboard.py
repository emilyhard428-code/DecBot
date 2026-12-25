"""/admin - dashboard, refresh, close."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.handlers.common import cfg_snapshot
from trading_bot.admin.menus import (
    CB_ADMIN_BACK,
    CB_ADMIN_CLOSE,
    CB_ADMIN_OPEN,
    CB_ADMIN_REFRESH,
    dashboard_kb,
)
from trading_bot.admin.services import analytics as analytics_service
from trading_bot.admin.texts import CLOSED, dashboard
from trading_bot.texts import welcome_text
from trading_bot.keyboards import buildAdminMenu

router = Router()


async def _render(message) -> None:
    cfg = await cfg_snapshot()
    stats = await analytics_service.dashboard_stats()
    text = dashboard(cfg, stats)
    kb = dashboard_kb()
    if isinstance(message, CallbackQuery):
        await message.message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    await state.clear()
    await _render(message)


@router.callback_query(lambda c: c.data == CB_ADMIN_OPEN)
async def admin_open(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


@router.callback_query(lambda c: c.data == CB_ADMIN_REFRESH)
async def admin_refresh(callback: CallbackQuery, state: FSMContext):
    await callback.answer("🔄 Refreshed")
    await _render(callback)


@router.callback_query(lambda c: c.data == CB_ADMIN_CLOSE)
async def admin_close(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(CLOSED)
    # Return the admin to the user-facing bot menu.
    await callback.message.answer(
        welcome_text(callback.from_user.username or callback.from_user.first_name or "Admin")
    )


@router.callback_query(lambda c: c.data == CB_ADMIN_BACK)
async def admin_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(
        welcome_text(callback.from_user.username or callback.from_user.first_name or "Admin"),
        reply_markup=buildAdminMenu(),
    )
