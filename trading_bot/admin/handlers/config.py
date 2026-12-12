"""⚙️ Bot Config — maintenance, chain toggles, copy trading, limits, RPCs."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.config_service import config_service
from trading_bot.admin.handlers.common import audit, cfg_snapshot
from trading_bot.admin.menus import (
    CB_ADMIN_CFG_COPY,
    CB_ADMIN_CFG_EVM,
    CB_ADMIN_CFG_LIMITS,
    CB_ADMIN_CFG_MAINTENANCE,
    CB_ADMIN_CFG_RPC,
    CB_ADMIN_CFG_SOLANA,
    CB_ADMIN_CONFIG,
    back_to_admin_kb,
    config_kb,
)
from trading_bot.admin.states import AdminStates
from trading_bot.admin.texts import (
    INVALID_NUMBER,
    LIMITS_PROMPT,
    RPC_EVM_PROMPT,
    RPC_SOL_PROMPT,
    bot_config,
)
from trading_bot.utils.validation import parse_positive_number

router = Router()

# user-facing label per toggle key
TOGGLES = {
    CB_ADMIN_CFG_MAINTENANCE: ("maintenance_mode", "Maintenance Mode"),
    CB_ADMIN_CFG_COPY: ("copy_enabled", "Copy Trading"),
    CB_ADMIN_CFG_SOLANA: ("solana_enabled", "Solana Chain"),
    CB_ADMIN_CFG_EVM: ("evm_enabled", "EVM Chain"),
}


async def _render(callback: CallbackQuery) -> None:
    cfg = await cfg_snapshot()
    await callback.message.edit_text(bot_config(cfg), reply_markup=config_kb(cfg))


@router.callback_query(F.data == CB_ADMIN_CONFIG)
async def config_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


@router.callback_query(F.data.in_(list(TOGGLES.keys())))
async def toggle(callback: CallbackQuery):
    key, label = TOGGLES[callback.data]
    current = bool(await config_service.get(key))
    await config_service.set(key, not current)
    await audit(callback.from_user.id, f"toggled {label}", None, "ON" if not current else "OFF")
    await callback.answer(f"{label}: {'ON' if not current else 'OFF'}")
    await _render(callback)


# --- Trade limits ---------------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_CFG_LIMITS)
async def limits_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.limits)
    await callback.answer()
    await callback.message.edit_text(LIMITS_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.limits)
async def limits_value(message: Message, state: FSMContext):
    parts = (message.text or "").split()
    if len(parts) != 4:
        await message.answer(LIMITS_PROMPT)
        return
    values = [parse_positive_number(p) for p in parts]
    if any(v is None for v in values):
        await message.answer(INVALID_NUMBER)
        return
    min_sol, max_sol, min_eth, max_eth = values
    if min_sol >= max_sol or min_eth >= max_eth:
        await message.answer("❌ Minimum must be lower than maximum.")
        return

    await config_service.set("min_trade_sol", min_sol)
    await config_service.set("max_trade_sol", max_sol)
    await config_service.set("min_trade_eth", min_eth)
    await config_service.set("max_trade_eth", max_eth)
    await audit(message.from_user.id, "set trade limits", None,
                f"{min_sol}/{max_sol} SOL, {min_eth}/{max_eth} ETH")
    await state.clear()
    await message.answer(
        f"✅ Limits updated.\n`{min_sol:g}`–`{max_sol:g}` SOL\n`{min_eth:g}`–`{max_eth:g}` ETH",
        reply_markup=back_to_admin_kb(),
    )


# --- RPC endpoints --------------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_CFG_RPC)
async def rpc_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(
        "🌐 **Update RPC Endpoints**\n\nChoose a chain:",
        reply_markup=_rpc_kb(),
    )


def _rpc_kb():
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⛓️ Solana RPC", callback_data="admin:cfg:rpc:solana")],
        [InlineKeyboardButton(text="⛓️ EVM RPC", callback_data="admin:cfg:rpc:evm")],
        [InlineKeyboardButton(text="⬅️ Back", callback_data="admin:back")],
    ])


@router.callback_query(F.data == "admin:cfg:rpc:solana")
async def sol_rpc_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.sol_rpc)
    await callback.answer()
    await callback.message.edit_text(RPC_SOL_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.sol_rpc)
async def sol_rpc_value(message: Message, state: FSMContext):
    url = (message.text or "").strip()
    if not url.startswith(("http://", "https://", "ws://", "wss://")):
        await message.answer("❌ Send a valid URL starting with `https://`.")
        return
    await config_service.set("solana_rpc_url", url)
    await audit(message.from_user.id, "updated Solana RPC", None, url)
    await state.clear()
    await message.answer("✅ Solana RPC updated.", reply_markup=back_to_admin_kb())


@router.callback_query(F.data == "admin:cfg:rpc:evm")
async def evm_rpc_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.evm_rpc)
    await callback.answer()
    await callback.message.edit_text(RPC_EVM_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.evm_rpc)
async def evm_rpc_value(message: Message, state: FSMContext):
    url = (message.text or "").strip()
    if not url.startswith(("http://", "https://", "ws://", "wss://")):
        await message.answer("❌ Send a valid URL starting with `https://`.")
        return
    await config_service.set("evm_rpc_url", url)
    await audit(message.from_user.id, "updated EVM RPC", None, url)
    await state.clear()
    await message.answer("✅ EVM RPC updated.", reply_markup=back_to_admin_kb())