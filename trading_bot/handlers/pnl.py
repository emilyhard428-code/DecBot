"""PnL summary view."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from trading_bot.keyboards import CB_MAIN_PNL, back_only_kb
from trading_bot.texts import pnl_view

router = Router()


@router.callback_query(F.data == CB_MAIN_PNL)
async def pnl_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(pnl_view(), reply_markup=back_only_kb())
