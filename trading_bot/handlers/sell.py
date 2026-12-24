"""Sell flow: Chain -> Wallet check -> Token/position -> Percentage/amount."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import is_admin
from trading_bot.admin.config_service import config_service
from trading_bot.dependencies import dex
from trading_bot.keyboards import (
    CB_MAIN_SELL,
    CB_SELL_CHAIN_EVM,
    CB_SELL_CHAIN_SOL,
    chain_selection_kb,
    main_menu_kb,
    wallets_empty_kb,
)
from trading_bot.states import SellStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    EXECUTING_SELL,
    INVALID_MINT,
    INVALID_PERCENT,
    SELL_CHAIN_PROMPT,
    WALLETS_EMPTY,
    sell_amount_prompt,
    sell_success,
    sell_token_prompt,
)
from trading_bot.utils.validation import parse_percent

router = Router()


def _chain_from_data(data: str) -> str:
    return "solana" if data == CB_SELL_CHAIN_SOL else "evm"


@router.callback_query(F.data == CB_MAIN_SELL)
async def sell_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SellStates.chain)
    await callback.answer()
    await callback.message.edit_text(SELL_CHAIN_PROMPT, reply_markup=chain_selection_kb("sell"))


@router.callback_query(SellStates.chain, F.data.in_([CB_SELL_CHAIN_SOL, CB_SELL_CHAIN_EVM]))
async def sell_chain(callback: CallbackQuery, state: FSMContext):
    chain = _chain_from_data(callback.data)
    await state.update_data(chain=chain)

    # Check if user has a wallet for this chain before proceeding
    wallet = await db.get_wallet(callback.from_user.id, chain)
    if wallet is None:
        await state.clear()
        await callback.answer()
        await callback.message.edit_text(
            WALLETS_EMPTY,
            reply_markup=wallets_empty_kb(),
        )
        return

    await state.set_state(SellStates.token)
    await callback.answer()
    await callback.message.edit_text(sell_token_prompt(chain))


@router.message(SellStates.token)
async def sell_token(message: Message, state: FSMContext):
    token = message.text.strip()
    if len(token) < 8:
        await message.answer(INVALID_MINT)
        return

    # Fetch user's buy trades for this token on this chain
    data = await state.get_data()
    chain = data["chain"]
    user_id = message.from_user.id

    trades = await db.user_trade_history(user_id)
    # Filter for buy trades of this token on this chain
    relevant_trades = [
        t for t in trades
        if t["chain"] == chain and t["token"] == token and t["side"] == "buy"
    ]

    if relevant_trades:
        trade_text = f"📜 <b>Your trades for {token} on {chain.capitalize()}:</b>\n\n"
        for t in relevant_trades:
            trade_text += f"• Bought {t['amount']} | {t['created_at']} | Status: {t['status']}\n"
        trade_text += f"\nEnter the % you want to sell (1-100):"
        await message.answer(trade_text)
    else:
        await message.answer(
            f"⚠️ No buy trades found for <code>{token}</code> on {chain.capitalize()}.\n"
            f"You cannot sell a position you don't have.\n\n"
            f"Send a different token address or /cancel."
        )
        return

    await state.update_data(token=token)
    await state.set_state(SellStates.amount)


@router.message(SellStates.amount)
async def sell_amount(message: Message, state: FSMContext):
    percent = parse_percent(message.text)
    if percent is None:
        await message.answer(INVALID_PERCENT)
        return

    data = await state.get_data()
    chain = data["chain"]
    token = data["token"]
    await state.update_data(percent=percent)
    await message.answer(EXECUTING_SELL)

    wallet = await db.get_wallet(message.from_user.id, chain)
    if wallet is None:
        await state.clear()
        await message.answer(WALLETS_EMPTY, reply_markup=wallets_empty_kb())
        return

    result = await dex.execute_sell(chain, token, percent, wallet)

    # Record the trade + fee so admin analytics / volume / fees are real.
    fee_pct = await config_service.swap_fee_percent()
    notional = percent / 100.0
    await db.record_trade(
        message.from_user.id, chain, "sell", token,
        amount=notional, volume=notional, fee=notional * (fee_pct / 100.0),
        status="success" if result.get("ok") else "failed",
    )

    await state.clear()
    await message.answer(sell_success(chain, token, percent, wallet),
                         reply_markup=main_menu_kb(await is_admin(message.from_user.id)))
