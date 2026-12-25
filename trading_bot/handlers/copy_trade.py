"""Copy trading: view targets, add, toggle, set rules."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.dependencies import config
from trading_bot.keyboards import (
    CB_COPY_ADD,
    CB_COPY_BACK,
    CB_COPY_RULE_AMOUNT,
    CB_COPY_RULE_SLIPPAGE,
    CB_COPY_RULES,
    CB_COPY_TOGGLE_PREFIX,
    CB_MAIN_COPY,
    copy_kb,
    copy_rules_kb,
)
from trading_bot.services.wallet_service import validate_address
from trading_bot.states import CopyTradeStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    COPY_ADD_INVALID,
    COPY_ADD_PROMPT,
    COPY_RULE_AMOUNT_PROMPT,
    COPY_RULE_SLIPPAGE_PROMPT,
    COPY_RULES_PROMPT,
    INVALID_AMOUNT,
    INVALID_PERCENT,
    copy_view,
)
from trading_bot.utils.validation import parse_percent, parse_positive_number

router = Router()


@router.callback_query(F.data == CB_MAIN_COPY)
async def copy_view_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    # Check if user has a wallet imported
    wallet = await db.get_wallet(callback.from_user.id, "solana")
    if not wallet:
        await callback.message.edit_text(
            "âš ï¸ <b>Wallet Required</b>\n\n"
            "You must import a wallet before you can use copy trading.\n\n"
            "Please import a Solana wallet first, then return to Copy Trade.",
            reply_markup=copy_kb([])
        )
        return
    targets = await db.list_copy_targets(callback.from_user.id)
    await callback.message.edit_text(copy_view(targets, config), reply_markup=copy_kb(targets))


# --- Add target ----------------------------------------------------------
@router.callback_query(F.data == CB_COPY_ADD)
async def copy_add_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(CopyTradeStates.address)
    await callback.answer()
    await callback.message.edit_text(COPY_ADD_PROMPT)


@router.message(CopyTradeStates.address)
async def copy_add_address(message: Message, state: FSMContext):
    address = message.text.strip()
    if validate_address("solana", address):
        chain = "solana"
    elif validate_address("evm", address):
        chain = "evm"
    else:
        await message.answer(COPY_ADD_INVALID)
        return

    await db.add_copy_target(message.from_user.id, chain, address)
    await state.clear()
    targets = await db.list_copy_targets(message.from_user.id)
    await message.answer(copy_view(targets, config), reply_markup=copy_kb(targets))


# --- Toggle --------------------------------------------------------------
@router.callback_query(F.data.startswith(CB_COPY_TOGGLE_PREFIX))
async def copy_toggle(callback: CallbackQuery):
    target_id = int(callback.data.split(":")[-1])
    await db.toggle_copy_target(target_id)
    await callback.answer()
    targets = await db.list_copy_targets(callback.from_user.id)
    await callback.message.edit_text(copy_view(targets, config), reply_markup=copy_kb(targets))


# --- Rules ---------------------------------------------------------------
@router.callback_query(F.data == CB_COPY_RULES)
async def copy_rules(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(COPY_RULES_PROMPT, reply_markup=copy_rules_kb())


@router.callback_query(F.data == CB_COPY_BACK)
async def copy_rules_back(callback: CallbackQuery):
    await callback.answer()
    targets = await db.list_copy_targets(callback.from_user.id)
    await callback.message.edit_text(copy_view(targets, config), reply_markup=copy_kb(targets))


@router.callback_query(F.data == CB_COPY_RULE_AMOUNT)
async def copy_rule_amount_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(CopyTradeStates.amount)
    await callback.answer()
    await callback.message.edit_text(COPY_RULE_AMOUNT_PROMPT)


@router.message(CopyTradeStates.amount)
async def copy_rule_amount_value(message: Message, state: FSMContext):
    amount = parse_positive_number(message.text)
    if amount is None:
        await message.answer(INVALID_AMOUNT)
        return
    if amount < 2.0:
        await message.answer(
            "⚠️ Minimum copy buy amount is 2 SOL."
        )
        return
    await db.update_settings(message.from_user.id, default_buy_amount=amount)
    await state.clear()
    await message.answer("✅ Copy buy amount updated.", reply_markup=copy_rules_kb())


@router.callback_query(F.data == CB_COPY_RULE_SLIPPAGE)
async def copy_rule_slippage_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(CopyTradeStates.slippage)
    await callback.answer()
    await callback.message.edit_text(COPY_RULE_SLIPPAGE_PROMPT)


@router.message(CopyTradeStates.slippage)
async def copy_rule_slippage_value(message: Message, state: FSMContext):
    percent = parse_percent(message.text)
    if percent is None:
        await message.answer(INVALID_PERCENT)
        return
    await db.update_settings(message.from_user.id, slippage=percent / 100)
    await state.clear()
    await message.answer("✅ Copy slippage updated.", reply_markup=copy_rules_kb())
