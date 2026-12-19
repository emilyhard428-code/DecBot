"""Wallet management: view, import, replace, remove."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.dependencies import dex
from trading_bot.keyboards import (
    CB_MAIN_WALLET,
    CB_WALLET_IMPORT_EVM,
    CB_WALLET_IMPORT_SOL,
    CB_WALLET_REMOVE_EVM,
    CB_WALLET_REMOVE_SOL,
    CB_WALLET_REPLACE_EVM,
    CB_WALLET_REPLACE_SOL,
    main_menu_kb,
    wallet_view_kb,
    wallets_empty_kb,
)
from trading_bot.services.wallet_service import derive_address, validate_secret, encrypt_private_key
from trading_bot.states import ImportWalletStates, ReplaceWalletStates
from trading_bot.storage.database import db
from trading_bot.texts import (
    IMPORT_INVALID,
    IMPORT_PROMPT,
    NEXT_PROMPT,
    WALLETS_EMPTY,
    import_success,
    wallet_view,
)

router = Router()

SOLANA_CALLBACKS = {
    CB_WALLET_IMPORT_SOL, CB_WALLET_REPLACE_SOL, CB_WALLET_REMOVE_SOL,
}


def _chain_from_data(data: str) -> str:
    return "solana" if data in SOLANA_CALLBACKS else "evm"


async def _show_wallets(callback: CallbackQuery) -> None:
    """Show the wallet view for the first available wallet, or the empty state."""
    sol = await db.get_wallet(callback.from_user.id, "solana")
    evm = await db.get_wallet(callback.from_user.id, "evm")
    if sol is None and evm is None:
        await callback.message.edit_text(WALLETS_EMPTY, reply_markup=wallets_empty_kb())
        return
    chain = "solana" if sol else "evm"
    wallet = sol or evm
    balance = await dex.get_balance(chain, wallet["address"])
    await callback.message.edit_text(
        wallet_view(chain, wallet["address"], balance),
        reply_markup=wallet_view_kb(chain),
    )


# --- View ----------------------------------------------------------------
@router.callback_query(F.data == CB_MAIN_WALLET)
async def wallet_view_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _show_wallets(callback)


# --- Import --------------------------------------------------------------
@router.callback_query(F.data.in_([CB_WALLET_IMPORT_SOL, CB_WALLET_IMPORT_EVM]))
async def import_start(callback: CallbackQuery, state: FSMContext):
    chain = _chain_from_data(callback.data)
    await state.update_data(chain=chain)
    await state.set_state(ImportWalletStates.secret)
    await callback.answer()
    await callback.message.edit_text(IMPORT_PROMPT)


@router.message(ImportWalletStates.secret)
async def import_secret(message: Message, state: FSMContext):
    secret = message.text.strip()
    # Immediately delete the sensitive message for the user's safety.
    try:
        await message.delete()
    except Exception:
        pass

    if not validate_secret(secret):
        await message.answer(IMPORT_INVALID)
        return

    data = await state.get_data()
    chain = data["chain"]
    address = derive_address(chain, secret)
    encrypted_secret = encrypt_private_key(secret)
    await db.set_wallet(message.from_user.id, chain, address, encrypted_secret)
    await state.clear()
    await message.answer(import_success(chain, address))
    await message.answer(NEXT_PROMPT, reply_markup=main_menu_kb())


# --- Replace -------------------------------------------------------------
@router.callback_query(F.data.in_([CB_WALLET_REPLACE_SOL, CB_WALLET_REPLACE_EVM]))
async def replace_start(callback: CallbackQuery, state: FSMContext):
    chain = _chain_from_data(callback.data)
    await state.update_data(chain=chain)
    await state.set_state(ReplaceWalletStates.secret)
    await callback.answer()
    await callback.message.edit_text(IMPORT_PROMPT)


@router.message(ReplaceWalletStates.secret)
async def replace_secret(message: Message, state: FSMContext):
    secret = message.text.strip()
    try:
        await message.delete()
    except Exception:
        pass

    if not validate_secret(secret):
        await message.answer(IMPORT_INVALID)
        return

    data = await state.get_data()
    chain = data["chain"]
    address = derive_address(chain, secret)
    encrypted_secret = encrypt_private_key(secret)
    await db.set_wallet(message.from_user.id, chain, address, encrypted_secret)
    await state.clear()
    await message.answer(import_success(chain, address))
    await message.answer(NEXT_PROMPT, reply_markup=main_menu_kb())


# --- Remove --------------------------------------------------------------
@router.callback_query(F.data.in_([CB_WALLET_REMOVE_SOL, CB_WALLET_REMOVE_EVM]))
async def remove_wallet(callback: CallbackQuery, state: FSMContext):
    chain = _chain_from_data(callback.data)
    await db.remove_wallet(callback.from_user.id, chain)
    await callback.answer()
    await _show_wallets(callback)
