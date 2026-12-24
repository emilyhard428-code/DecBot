"""Admin: bot stats and message-a-user (two-step flow)."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import is_admin
from trading_bot.admin.handlers.common import audit
from trading_bot.admin.menus import (
    CB_ADMIN_BACK,
    back_to_admin_kb,
)
from trading_bot.admin.states import AdminStates
from trading_bot.admin.services import analytics as analytics_service
import trading_bot.storage.database as dbmod

router = Router()


# --- Bot Stats -----------------------------------------------------------
@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        await callback.answer("⚠️ Unauthorized access.", show_alert=True)
        return
    await state.clear()
    stats = await analytics_service.dashboard_stats()
    text = (
        "📊 **Bot Stats**\n\n"
        f"Total Users: `{stats['total_users']}`\n"
        f"Active (24h): `{stats['active_24h']}`\n"
        f"24h Volume: `{stats['vol_sol']:.4f} SOL` | `{stats['vol_eth']:.4f} ETH`\n"
        f"Fees Collected (24h): `{stats['fees_24h']:.6f}`\n"
    )
    await callback.answer()
    await callback.message.edit_text(text, reply_markup=back_to_admin_kb())


# --- Message a User (step 1: lookup) -------------------------------------
@router.callback_query(F.data == "admin:msg:user")
async def msg_user_start(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        await callback.answer("⚠️ Unauthorized access.", show_alert=True)
        return
    await state.set_state(AdminStates.message_user_lookup)
    await callback.answer()
    await callback.message.edit_text(
        "Enter the username or user ID of the person you want to message:",
        reply_markup=back_to_admin_kb(),
    )


@router.message(AdminStates.message_user_lookup)
async def msg_user_lookup(message: Message, state: FSMContext):
    term = (message.text or "").strip()
    if not term:
        await message.answer("Please send a username or user ID.")
        return

    # Try by numeric ID first
    user = None
    if term.isdigit():
        user = await dbmod.db.get_user(int(term))

    # Fall back to search by username/address
    if not user:
        matches = await dbmod.db.find_users(term.lstrip("@"))
        if matches:
            user = matches[0]

    if not user:
        await message.answer(
            "⚠️ User not found. Make sure they've started the bot before.",
            reply_markup=back_to_admin_kb(),
        )
        await state.clear()
        return

    target_id = user["user_id"]
    target_name = user.get("username") or str(target_id)
    await state.update_data(msg_target_id=target_id, msg_target_name=target_name)
    await state.set_state(AdminStates.message_user_content)
    await message.answer(
        "Enter the message you want to send:",
        reply_markup=back_to_admin_kb(),
    )


# --- Message a User (step 2: send) ---------------------------------------
@router.message(AdminStates.message_user_content)
async def msg_user_content(message: Message, state: FSMContext):
    data = await state.get_data()
    target_id = data.get("msg_target_id")
    target_name = data.get("msg_target_name", "unknown")

    if not target_id:
        await message.answer("⚠️ Session expired. Please try again.")
        await state.clear()
        return

    try:
        await message.bot.send_message(target_id, message.text or "")
        await message.answer(
            f"✅ Message sent to {target_name}.",
            reply_markup=back_to_admin_kb(),
        )
        await audit(message.from_user.id, "msg_user", str(target_id), "delivered")
    except Exception:
        await message.answer(
            "⚠️ Couldn't deliver — this user has blocked the bot.",
            reply_markup=back_to_admin_kb(),
        )
        await audit(message.from_user.id, "msg_user", str(target_id), "blocked")

    await state.clear()
