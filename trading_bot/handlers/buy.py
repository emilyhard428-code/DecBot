"""Buy flow: Chain -> Mint -> Amount -> Execute (with wallet check)."""
from aiogram import F, Router
from datetime import datetime
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, InlineKeyboardButton, InlineKeyboardMarkup

from trading_bot.admin.access import is_admin
from trading_bot.admin.config_service import config_service
from trading_bot.dependencies import dex
from trading_bot.middlewares.guard import check_amount
from trading_bot.keyboards import (
    CB_BUY_CHAIN_EVM,
    CB_BUY_CHAIN_SOL,
    CB_MAIN_BUY,
    CB_BACK_MAIN,
    chain_selection_kb,
    main_menu_kb,
    wallets_empty_kb,
)
from trading_bot.states import BuyStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    BUY_CHAIN_PROMPT,
    CHAIN_CURRENCY,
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


def _buy_confirm_kb() -> InlineKeyboardMarkup:
    """Keyboard for the buy confirmation screen."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="â¬…ï¸ Back to Main", callback_data=CB_BACK_MAIN)],
    ])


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

    # Fetch token info from DexScreener
    data = await state.get_data()
    chain = data["chain"]
    token_info = await dex.get_token_info(chain, mint)

    if token_info:
        price_usd = token_info.get('price_usd')
        price_native = token_info.get('price_native')
        liquidity_usd = token_info.get('liquidity_usd')
        volume_24h = token_info.get('volume_24h')
        market_cap = token_info.get('market_cap')

        price_str = f"${float(price_usd):.10f} USD" if price_usd else "N/A"
        if price_native:
            native_symbol = 'SOL' if chain == 'solana' else 'ETH'
            price_str += f" ({float(price_native):.10f} {native_symbol})"

        liquidity_str = f"${float(liquidity_usd):,.2f}" if liquidity_usd else "N/A"
        volume_str = f"${float(volume_24h):,.2f}" if volume_24h else "N/A"
        mc_str = f"${float(market_cap):,.2f}" if market_cap else "N/A"

        info_text = (
            f"<b>{token_info.get('name', 'Unknown')} | {token_info.get('symbol', 'UNK')}/{chain.upper()} ({'🚀' if chain == 'solana' else '🔷'} {chain.upper()})</b>\n\n"
            f"<code>{mint}</code>\n"
            f"DEX: {token_info.get('dex', 'Unknown').upper()}\n"
            f"Platform: 🚀 Pump.fun\n\n"
            f"📊 Market Cap: {mc_str}\n"
            f"⚖️ Liquidity: {liquidity_str}\n"
            f"💸 Price: {price_str}\n"
            f"📈 24h Volume: {volume_str}\n"
            f"🧮 Tax: B: 0 % • S: 0 % • T: 0 %\n\n"
            f"💳 Balance:\n\n"
            f"{'_' * 40}\n"
            f"♻️ 🕟 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        # Send token info as a separate message
        await message.answer(info_text, disable_web_page_preview=True)
    else:
        await message.answer(f"⚠️ Could not fetch token info for <code>{mint}</code>. Proceed with caution.")

    # Send separate "Proceed with buy?" message with keyboard
    await message.answer(
        f"Proceed with buy? Send the amount in {CHAIN_CURRENCY[chain].upper()}.",
        reply_markup=_buy_confirm_kb(),
    )

    await state.update_data(mint=mint)
    await state.set_state(BuyStates.amount)


@router.message(BuyStates.amount)
async def buy_amount(message: Message, state: FSMContext):
    amount = parse_positive_number(message.text)
    if amount is None:
        await message.answer(INVALID_AMOUNT)
        return

    data = await state.get_data()
    chain = data.get("chain")
    mint = data.get("mint")
    if not chain or not mint:
        await message.answer(
            "⚠️ Session expired. Please start over from the Buy menu."
        )
        await state.clear()
        return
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
