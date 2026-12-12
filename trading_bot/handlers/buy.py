"""Buy flow: Chain -> Mint -> Amount -> Execute (with wallet check)."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import is_admin
from trading_bot.admin.config_service import config_service
from trading_bot.dependencies import dex
from trading_bot.middlewares.guard import check_amount
from trading_bot.keyboards import (
    CB_BUY_CHAIN_EVM,
    CB_BUY_CHAIN_SOL,
    CB_MAIN_BUY,
    chain_selection_kb,
    main_menu_kb,
    wallets_empty_kb,
)
from trading_bot.states import BuyStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    BUY_CHAIN_PROMPT,
    EXECUTING_BUY,
    INVALID_AMOUNT,
    INVALID_MINT,
    WALLETS_EMPTY,
    buy_amount_prompt,
    buy_mint_prompt,
    buy_success,
)
from trading_bot.utils.validation import parse_positive_number

router = Router()


def _chain_from_data(data: str) -> str:
    return "solana" if data == CB_BUY_CHAIN_SOL else "evm"


@router.callback_query(F.data == CB_MAIN_BUY)
async def buy_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BuyStates.chain)
    await callback.answer()
    await callback.message.edit_text(BUY_CHAIN_PROMPT, reply_markup=chain_selection_kb("buy"))


@router.callback_query(BuyStates.chain, F.data.in_([CB_BUY_CHAIN_SOL, CB_BUY_CHAIN_EVM]))
async def buy_chain(callback: CallbackQuery, state: FSMContext):
    chain = _chain_from_data(callback.data)
    await state.update_data(chain=chain)
    await state.set_state(BuyStates.mint)
    await callback.answer()
    await callback.message.edit_text(buy_mint_prompt(chain))


@router.message(BuyStates.mint)
async def buy_mint(message: Message, state: FSMContext):
    mint = message.text.strip()
    if len(mint) < 8:
        await message.answer(INVALID_MINT)
        return
    await state.update_data(mint=mint)
    await state.set_state(BuyStates.amount)
    data = await state.get_data()
    await message.answer(buy_amount_prompt(data["chain"]))


@router.message(BuyStates.amount)
async def buy_amount(message: Message, state: FSMContext):
    amount = parse_positive_number(message.text)
    if amount is None:
        await message.answer(INVALID_AMOUNT)
        return

    data = await state.get_data()
    chain = data["chain"]
    mint = data["mint"]
    await state.update_data(amount=amount)

    # Enforce admin-configured min/max trade limits.
    limit_error = await check_amount(chain, amount)
    if limit_error:
        await message.answer(limit_error)
        return

    await message.answer(EXECUTING_BUY)

    wallet = await db.get_wallet(message.from_user.id, chain)
    if wallet is None:
        # No wallet for this chain -> show empty wallets state (Screen E).
        await state.clear()
        await message.answer(WALLETS_EMPTY, reply_markup=wallets_empty_kb())
        return

    result = await dex.execute_buy(chain, mint, amount, wallet)

    # Record the trade + fee so admin analytics / volume / fees are real.
    fee_pct = await config_service.swap_fee_percent()
    fee = amount * (fee_pct / 100.0)
    await db.record_trade(
        message.from_user.id, chain, "buy", mint,
        amount=amount, volume=amount, fee=fee,
        status="success" if result.get("ok") else "failed",
    )

    await state.clear()
    await message.answer(
        buy_success(chain, mint, amount, wallet),
        reply_markup=main_menu_kb(await is_admin(message.from_user.id)),
    )
