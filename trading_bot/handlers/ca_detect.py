"""Contract Address detection handler.

Detects CAs in any message and shows token info from DexScreener with action keyboard.
"""
from datetime import datetime
import re
import time
from collections import defaultdict
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.fsm.context import FSMContext

from trading_bot.dependencies import dex
from trading_bot.storage.database import db
from trading_bot.admin.config_service import config_service
from trading_bot.admin.access import is_admin
from trading_bot.middlewares.guard import check_amount
from trading_bot.keyboards import (
    CB_BACK_MAIN,
    CB_WALLET_IMPORT_SOL,
    CB_WALLET_IMPORT_EVM,
    main_menu_kb,
    wallets_empty_kb,
    ca_group_kb,
)
from trading_bot.states import BuyStates
from trading_bot.texts import (
    CHAIN_CURRENCY,
    EXECUTING_BUY,
    INVALID_AMOUNT,
    WALLETS_EMPTY,
    buy_success,
)
from trading_bot.utils.validation import parse_positive_number

router = Router()

# Regex patterns for contract addresses
SOLANA_CA_PATTERN = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
EVM_CA_PATTERN = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
PUMP_FUN_PATTERN = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}pump\b")

# Callback data for CA token info keyboard
CB_CA_CANCEL = "ca:cancel"
CB_CA_SWAP = "ca:swap"
CB_CA_BUY_1 = "ca:buy:1"
CB_CA_BUY_5 = "ca:buy:5"
CB_CA_BUY_X = "ca:buy:x"
CB_CA_REFRESH = "ca:refresh"
CB_CA_BACK = "ca:back"

# Emoji mapping for chains
CHAIN_EMOJI = {
    'solana': '🚀',
    'ethereum': '🔷',
    'bsc': '🟡',
    'polygon': '🔷',
    'arbitrum': '🔷',
    'optimism': '🔷',
    'base': '🔷',
    'avalanche': '🔷',
}


# Cooldown: (chat_id, address) -> last_timestamp
CA_COOLDOWN_SECONDS = 30
_ca_cooldowns: dict = {}

# Bot username cache for deep links
_bot_username: str | None = None


async def _get_bot_username(bot) -> str:
    global _bot_username
    if _bot_username is None:
        me = await bot.get_me()
        _bot_username = me.username or "bot"
    return _bot_username


def _check_cooldown(chat_id: int, address: str) -> bool:
    """Return True if the CA is on cooldown (should be ignored). Updates timestamp if not."""
    now = time.monotonic()
    key = (chat_id, address)
    last = _ca_cooldowns.get(key, 0)
    if now - last < CA_COOLDOWN_SECONDS:
        return True
    _ca_cooldowns[key] = now
    # Clean up old entries (older than 10x cooldown)
    cutoff = now - CA_COOLDOWN_SECONDS * 10
    for k in list(_ca_cooldowns):
        if _ca_cooldowns[k] < cutoff:
            del _ca_cooldowns[k]
    return False


def _extract_addresses(text: str):
    """Extract the first valid CA from text, returning (address, chain) or (None, None)."""
    if not text:
        return None, None

    solana_match = SOLANA_CA_PATTERN.search(text)
    evm_match = EVM_CA_PATTERN.search(text)
    pump_match = PUMP_FUN_PATTERN.search(text)

    address = None
    chain = None

    if pump_match:
        address = pump_match.group(0)
        chain = "solana"
    elif solana_match and not evm_match:
        address = solana_match.group(0)
        chain = "solana"
    elif evm_match:
        address = evm_match.group(0)
        chain = "evm"
    elif solana_match and evm_match:
        sol_idx = text.find(solana_match.group(0))
        evm_idx = text.find(evm_match.group(0))
        if sol_idx < evm_idx:
            address = solana_match.group(0)
            chain = "solana"
        else:
            address = evm_match.group(0)
            chain = "evm"

    return address, chain


async def _fetch_token_info(chain: str, address: str):
    """Fetch token info, trying the other chain as fallback. Returns (token_info, chain)."""
    token_info = await dex.get_token_info(chain, address)
    if not token_info:
        if chain == "solana":
            token_info = await dex.get_token_info("evm", address)
            if token_info:
                chain = "evm"
        else:
            token_info = await dex.get_token_info("solana", address)
            if token_info:
                chain = "solana"
    return token_info, chain

def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def detect_chain_from_address(address: str) -> str:
    """Detect chain from address format."""
    if address.startswith('0x') and len(address) == 42:
        return 'evm'
    return 'solana'


def format_token_info(token_info: dict, chain: str, address: str, show_balance: bool = True) -> str:
    """Format token info for display."""
    name = token_info.get('name', 'Unknown')
    symbol = token_info.get('symbol', 'UNK')
    dex_name = token_info.get('dex', 'Unknown')

    price_usd = token_info.get('price_usd')
    price_native = token_info.get('price_native')

    price_str = ''
    if price_usd:
        price_str += f'{float(price_usd):.10f} USD'
    if price_native:
        native_symbol = 'SOL' if chain == 'solana' else 'ETH'
        if price_str:
            price_str += f' ({float(price_native):.10f} {native_symbol})'
        else:
            price_str = f'{float(price_native):.10f} {native_symbol}'

    if not price_str:
        price_str = 'N/A'

    liquidity_usd = token_info.get('liquidity_usd')
    liquidity_str = f"${float(liquidity_usd):,.2f}" if liquidity_usd else 'N/A'

    volume_24h = token_info.get('volume_24h')
    volume_str = f"${float(volume_24h):,.2f}" if volume_24h else 'N/A'

    market_cap = token_info.get('market_cap') or token_info.get('fdv')
    market_cap_str = f"${float(market_cap):,.2f}" if market_cap else 'N/A'

    chain_emoji = CHAIN_EMOJI.get(chain, '🔗')
    chain_name = chain.capitalize()

    lines = [
        f'Token: {name} | {symbol}/{chain_name[:3].upper()} ({chain_emoji} {chain_name.upper()})',
        address,
        f'DEX: {dex_name.upper()}',
        '',
        f'📊 Market Cap: {market_cap_str}',
        f'⚖️ Liquidity: {liquidity_str}',
        f'💸 Price: {price_str}',
        f'📈 24h Volume: {volume_str}',
    ]

    if show_balance:
        lines.append('')
        lines.append(f'💳 Balance: N/A')

    if chain == 'solana':
        solscan_url = f'https://solscan.io/token/{address}'
        pumpfun_url = f'https://pump.fun/{address}' if address.endswith('pump') else None
        lines.append(f'{chain_emoji} CA ({solscan_url})')
        if pumpfun_url:
            lines.append(f'💊 Pumpfun ({pumpfun_url})')
    elif chain == 'evm':
        etherscan_url = f'https://etherscan.io/token/{address}'
        lines.append(f'{chain_emoji} CA ({etherscan_url})')

    lines.append('_' * 40)
    lines.append(f"♻️ 🕟 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    return "\n".join(lines)


def ca_keyboard(chain: str) -> InlineKeyboardMarkup:
    """Inline keyboard for CA token info display.

    Row 1: Cancel (full width)
    Row 2: Swap (full width)
    Row 3: Buy 1.0 SOL | Buy 5.0 SOL | Buy X SOL (side by side)
    Row 4: Refresh (full width)
    """
    currency = "SOL" if chain == "solana" else "ETH"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Cancel", callback_data=CB_CA_CANCEL)],
        [InlineKeyboardButton(text="✅ Swap", callback_data=CB_CA_SWAP)],
        [
            InlineKeyboardButton(text=f"Buy 1.0 {currency}", callback_data=CB_CA_BUY_1),
            InlineKeyboardButton(text=f"Buy 5.0 {currency}", callback_data=CB_CA_BUY_5),
            InlineKeyboardButton(text=f"Buy X {currency}", callback_data=CB_CA_BUY_X),
        ],
        [InlineKeyboardButton(text="🔄 Refresh", callback_data=CB_CA_REFRESH)],
    ])


def ca_wallets_empty_kb() -> InlineKeyboardMarkup:
    """Wallet-empty keyboard for CA context — Back returns to token info."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("+ Import Solana Key", CB_WALLET_IMPORT_SOL)],
        [_btn("+ Import EVM Key", CB_WALLET_IMPORT_EVM)],
        [_btn("⬅️ Back to Token Info", CB_CA_BACK)],
        [_btn("🏠 Go to Main Menu", CB_BACK_MAIN)],
    ])


@router.message(F.text | F.caption)
async def detect_ca(message: Message, state: FSMContext):
    """Detect contract addresses in messages and captions, show token info.

    In private chats: full token info with buy/swap buttons.
    In groups/supergroups: token info without wallet/trading, plus "Trade in private" deep link.
    """
    # Get text from message or caption (check both)
    text_parts = []
    if message.text:
        text_parts.append(message.text)
    if message.caption:
        text_parts.append(message.caption)
    text = " ".join(text_parts).strip()

    address, chain = _extract_addresses(text)
    if not address:
        return

    # Cooldown check per chat + address
    chat_id = message.chat.id
    if _check_cooldown(chat_id, address):
        return

    # Store chain and mint in state for callback handlers
    await state.update_data(ca_chain=chain, ca_mint=address)

    token_info, chain = await _fetch_token_info(chain, address)

    if not token_info:
        await message.reply(
            f"⚠️ Token info not available for <code>{address}</code>\n"
            f"Chain: {chain.capitalize()}",
        )
        return

    is_group = message.chat.type in ("group", "supergroup")
    show_balance = not is_group

    formatted = format_token_info(token_info, chain, address, show_balance=show_balance)
    await state.update_data(ca_formatted=formatted, ca_chain=chain)

    if is_group:
        # Group: no wallet/trading info, reply to the message, "Trade in private" button
        bot_username = await _get_bot_username(message.bot)
        await message.reply(
            formatted,
            reply_markup=ca_group_kb(bot_username, chain, address),
            disable_web_page_preview=True,
        )
    else:
        # Private: full behavior with buy buttons
        await message.answer(
            formatted,
            reply_markup=ca_keyboard(chain),
            disable_web_page_preview=True,
        )


# --- Callback handlers ---


@router.callback_query(F.data == CB_CA_CANCEL)
async def ca_cancel(callback: CallbackQuery, state: FSMContext):
    """Delete the token info message."""
    await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data == CB_CA_SWAP)
async def ca_swap(callback: CallbackQuery):
    """Swap is decorative/static — just confirm selection."""
    await callback.answer("Swap selected")


@router.callback_query(F.data.in_([CB_CA_BUY_1, CB_CA_BUY_5]))
async def ca_buy_fixed(callback: CallbackQuery, state: FSMContext):
    """Execute immediate market buy for 1.0 SOL or 5.0 SOL."""
    amount = float(callback.data.split(":")[-1])
    data = await state.get_data()
    chain = data.get("ca_chain", "solana")
    mint = data.get("ca_mint", "")

    wallet = await db.get_wallet(callback.from_user.id, chain)
    if wallet is None:
        await callback.answer()
        await callback.message.edit_text(
            WALLETS_EMPTY,
            reply_markup=ca_wallets_empty_kb(),
        )
        return

    await callback.answer()
    await callback.message.edit_text(EXECUTING_BUY)

    result = await dex.execute_buy(chain, mint, amount, wallet)

    fee_pct = await config_service.swap_fee_percent()
    fee = amount * (fee_pct / 100.0)
    await db.record_trade(
        callback.from_user.id, chain, "buy", mint,
        amount=amount, volume=amount, fee=fee,
        status="success" if result.get("ok") else "failed",
    )

    await state.clear()
    await callback.message.answer(
        buy_success(chain, mint, amount, wallet),
        reply_markup=main_menu_kb(await is_admin(callback.from_user.id)),
    )


@router.callback_query(F.data == CB_CA_BUY_X)
async def ca_buy_custom(callback: CallbackQuery, state: FSMContext):
    """Ask user for custom buy amount."""
    data = await state.get_data()
    chain = data.get("ca_chain", "solana")
    mint = data.get("ca_mint", "")

    # Check wallet before asking for amount — if no wallet, show import prompt now
    wallet = await db.get_wallet(callback.from_user.id, chain)
    if wallet is None:
        await callback.answer()
        await callback.message.edit_text(
            WALLETS_EMPTY,
            reply_markup=ca_wallets_empty_kb(),
        )
        return

    await state.update_data(chain=chain, mint=mint)
    await state.set_state(BuyStates.amount)
    await callback.answer()
    await callback.message.answer(
        f"Reply with the amount you wish to buy (0 - balance {CHAIN_CURRENCY[chain]}). Example: 0.1"
    )


@router.callback_query(F.data == CB_CA_REFRESH)
async def ca_refresh(callback: CallbackQuery, state: FSMContext):
    """Re-fetch token info and edit the existing message in place."""
    data = await state.get_data()
    chain = data.get("ca_chain", "solana")
    address = data.get("ca_mint", "")

    token_info = await dex.get_token_info(chain, address)

    if not token_info:
        if chain == 'solana':
            token_info = await dex.get_token_info('evm', address)
            if token_info:
                chain = 'evm'
        else:
            token_info = await dex.get_token_info('solana', address)
            if token_info:
                chain = 'solana'

    if token_info:
        formatted = format_token_info(token_info, chain, address)
        await state.update_data(ca_formatted=formatted, ca_chain=chain)
        await callback.message.edit_text(
            formatted,
            reply_markup=ca_keyboard(chain),
            disable_web_page_preview=True,
        )
        await callback.answer("Refreshed")
    else:
        await callback.answer("Could not refresh token info")


@router.callback_query(F.data == CB_CA_BACK)
async def ca_back(callback: CallbackQuery, state: FSMContext):
    """Return to the token info screen from wallet import or buy flow."""
    data = await state.get_data()
    chain = data.get("ca_chain", "solana")
    address = data.get("ca_mint", "")
    formatted = data.get("ca_formatted")

    if not address:
        await callback.answer()
        await callback.message.edit_text(
            "⚠️ Token info session expired. Please paste the contract address again.",
            reply_markup=main_menu_kb(await is_admin(callback.from_user.id)),
        )
        return

    # Re-fetch fresh token info if we don't have a cached version
    if not formatted:
        token_info = await dex.get_token_info(chain, address)
        if not token_info:
            if chain == 'solana':
                token_info = await dex.get_token_info('evm', address)
                if token_info:
                    chain = 'evm'
            else:
                token_info = await dex.get_token_info('solana', address)
                if token_info:
                    chain = 'solana'
        if token_info:
            formatted = format_token_info(token_info, chain, address)
            await state.update_data(ca_formatted=formatted, ca_chain=chain)

    if formatted:
        await callback.message.edit_text(
            formatted,
            reply_markup=ca_keyboard(chain),
            disable_web_page_preview=True,
        )
    else:
        await callback.message.edit_text(
            f"⚠️ Token info not available for <code>{address}</code>",
        )
    await callback.answer()
