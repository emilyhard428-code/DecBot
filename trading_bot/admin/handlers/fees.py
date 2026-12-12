"""💰 Fee & Treasury — swap fee, copy fee, treasury wallets."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.config_service import config_service
from trading_bot.admin.handlers.common import audit, cfg_snapshot
from trading_bot.admin.menus import (
    CB_ADMIN_FEE_COPY,
    CB_ADMIN_FEE_SWAP,
    CB_ADMIN_FEE_WALLET_EVM,
    CB_ADMIN_FEE_WALLET_SOL,
    CB_ADMIN_FEES,
    back_to_admin_kb,
    fees_kb,
)
from trading_bot.admin.services import analytics as analytics_service
from trading_bot.admin.states import AdminStates
from trading_bot.admin.texts import (
    FEE_COPY_PROMPT,
    FEE_SWAP_PROMPT,
    FEE_WALLET_EVM_PROMPT,
    FEE_WALLET_SOL_PROMPT,
    INVALID_ADDRESS,
    INVALID_PERCENT,
    fees,
)
from trading_bot.services.wallet_service import validate_address
from trading_bot.utils.validation import parse_percent

router = Router()


async def _render(callback: CallbackQuery) -> None:
    cfg = await cfg_snapshot()
    totals = await analytics_service.fee_totals()
    await callback.message.edit_text(fees(cfg, totals), reply_markup=fees_kb())


@router.callback_query(F.data == CB_ADMIN_FEES)
async def fees_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


# --- Swap fee -------------------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_FEE_SWAP)
async def swap_fee_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.swap_fee)
    await callback.answer()
    await callback.message.edit_text(FEE_SWAP_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.swap_fee)
async def swap_fee_value(message: Message, state: FSMContext):
    percent = parse_percent(message.text)
    if percent is None:
        await message.answer(INVALID_PERCENT)
        return
    await config_service.set("swap_fee_percent", percent)
    await audit(message.from_user.id, "updated Swap Fee", None, f"{percent}%")
    await state.clear()
    await message.answer(f"✅ Swap fee set to `{percent:.1f}%`.", reply_markup=fees_kb())


# --- Copy fee -------------------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_FEE_COPY)
async def copy_fee_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.copy_fee)
    await callback.answer()
    await callback.message.edit_text(FEE_COPY_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.copy_fee)
async def copy_fee_value(message: Message, state: FSMContext):
    percent = parse_percent(message.text)
    if percent is None:
        await message.answer(INVALID_PERCENT)
        return
    await config_service.set("copy_fee_percent", percent)
    await audit(message.from_user.id, "updated Copy Fee", None, f"{percent}%")
    await state.clear()
    await message.answer(f"✅ Copy-trade fee set to `{percent:.1f}%`.", reply_markup=fees_kb())


# --- Treasury wallets -----------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_FEE_WALLET_SOL)
async def sol_wallet_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.sol_wallet)
    await callback.answer()
    await callback.message.edit_text(FEE_WALLET_SOL_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.sol_wallet)
async def sol_wallet_value(message: Message, state: FSMContext):
    address = (message.text or "").strip()
    if not validate_address("solana", address):
        await message.answer(INVALID_ADDRESS)
        return
    await config_service.set("solana_fee_wallet", address)
    await audit(message.from_user.id, "set SOL fee wallet", address)
    await state.clear()
    await message.answer(f"✅ Solana fee wallet set to `{address}`.", reply_markup=fees_kb())


@router.callback_query(F.data == CB_ADMIN_FEE_WALLET_EVM)
async def evm_wallet_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.evm_wallet)
    await callback.answer()
    await callback.message.edit_text(FEE_WALLET_EVM_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.evm_wallet)
async def evm_wallet_value(message: Message, state: FSMContext):
    address = (message.text or "").strip()
    if not validate_address("evm", address):
        await message.answer(INVALID_ADDRESS)
        return
    await config_service.set("evm_fee_wallet", address)
    await audit(message.from_user.id, "set EVM fee wallet", address)
    await state.clear()
    await message.answer(f"✅ EVM fee wallet set to `{address}`.", reply_markup=fees_kb())