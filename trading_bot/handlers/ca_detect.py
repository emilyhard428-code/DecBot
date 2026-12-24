"""Contract Address detection handler.

Detects CAs in any message and shows token info from DexScreener."""
from datetime import datetime
import re
from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from trading_bot.dependencies import dex
from trading_bot.storage.database import db

router = Router()

# Regex patterns for contract addresses
# Solana: base58, typically 32-44 characters
SOLANA_CA_PATTERN = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
# EVM: 0x followed by 40 hex characters
EVM_CA_PATTERN = re.compile(r"\b0x[a-fA-F0-9]{40}\b")

# Known pump.fun pattern (ends with pump)
PUMP_FUN_PATTERN = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}pump\b")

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

def detect_chain_from_address(address: str) -> str:
    """Detect chain from address format."""
    if address.startswith('0x') and len(address) == 42:
        return 'evm'
    return 'solana'

def format_token_info(token_info: dict, chain: str, address: str) -> str:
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
        '',
        f'💳 Balance: N/A',
        '',
    ]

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

@router.message(F.text)
async def detect_ca(message: Message, state: FSMContext):
    """Detect contract addresses in messages and show token info."""
    current_state = await state.get_state()

    text = message.text.strip()

    solana_match = SOLANA_CA_PATTERN.search(text)
    evm_match = EVM_CA_PATTERN.search(text)

    pump_match = PUMP_FUN_PATTERN.search(text)

    address = None
    chain = None

    if pump_match:
        address = pump_match.group(0)
        chain = 'solana'
    elif solana_match and not evm_match:
        address = solana_match.group(0)
        chain = 'solana'
    elif evm_match:
        address = evm_match.group(0)
        chain = 'evm'
    elif solana_match and evm_match:
        sol_idx = text.find(solana_match.group(0))
        evm_idx = text.find(evm_match.group(0))
        if sol_idx < evm_idx:
            address = solana_match.group(0)
            chain = 'solana'
        else:
            address = evm_match.group(0)
            chain = 'evm'

    if not address:
        return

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

    if not token_info:
        await message.answer(
            f"⚠️ Token info not available for <code>{address}</code>\n"
            f"Chain: {chain.capitalize()}\n\n"
            f"Send the amount in {'SOL' if chain == 'solana' else 'ETH'} to proceed with buy.",
        )
        return

    formatted = format_token_info(token_info, chain, address)
    await message.answer(formatted, disable_web_page_preview=True)
