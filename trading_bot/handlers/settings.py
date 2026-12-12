"""Settings: slippage, priority fee, gas, default buy amount."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.keyboards import (
    CB_MAIN_SETTINGS,
    CB_SETTINGS_DEFAULT,
    CB_SETTINGS_FEE,
    CB_SETTINGS_GAS,
    CB_SETTINGS_SLIPPAGE,
    settings_kb,
)
from trading_bot.states import SettingsStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    INVALID_AMOUNT,
    INVALID_PERCENT,
    SETTINGS_VALUE_PROMPT,
    settings_view,
)
from trading_bot.utils.validation import parse_positive_number

router = Router()

FIELD_MAP = {
    CB_SETTINGS_SLIPPAGE: "slippage",
    CB_SETTINGS_FEE: "priority_fee",
    CB_SETTINGS_GAS: "gas",
    CB_SETTINGS_DEFAULT: "default_buy_amount",
}


@router.callback_query(F.data == CB_MAIN_SETTINGS)
async def settings_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    s = await db.get_settings(callback.from_user.id)
    await callback.message.edit_text(settings_view(s), reply_markup=settings_kb())


@router.callback_query(F.data.in_(FIELD_MAP))
async def settings_edit(callback: CallbackQuery, state: FSMContext):
    field = FIELD_MAP[callback.data]
    await state.update_data(field=field)
    await state.set_state(SettingsStates.value)
    await callback.answer()
    await callback.message.edit_text(SETTINGS_VALUE_PROMPT)


@router.message(SettingsStates.value)
async def settings_value(message: Message, state: FSMContext):
    data = await state.get_data()
    field = data["field"]

    value = parse_positive_number(message.text)
    if value is None:
        await message.answer(INVALID_AMOUNT)
        return

    if field == "slippage":
        if value > 100:
            await message.answer(INVALID_PERCENT)
            return
        value = value / 100

    await db.update_settings(message.from_user.id, **{field: value})
    await state.clear()
    s = await db.get_settings(message.from_user.id)
    await message.answer("✅ Settings updated.")
    await message.answer(settings_view(s), reply_markup=settings_kb())
