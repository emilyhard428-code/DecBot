"""ðŸš¨ Security & Logs — audit trail, error logs, admin management."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.access import all_admin_ids, is_super_admin
from trading_bot.admin.handlers.common import audit
from trading_bot.admin.menus import (
    CB_ADMIN_ADMIN_ADD,
    CB_ADMIN_ADMIN_REMOVE,
    CB_ADMIN_SEC_ADMINS,
    CB_ADMIN_SEC_AUDIT,
    CB_ADMIN_SEC_ERRORS,
    CB_ADMIN_SECURITY,
    back_to_admin_kb,
    manage_admins_kb,
    remove_admin_kb,
    security_kb,
)
from trading_bot.admin.services import analytics as analytics_service
from trading_bot.admin.states import AdminStates
from trading_bot.admin.texts import (
    ADMIN_ADD_PROMPT,
    ADMIN_ADDED,
    ADMIN_LIST_EMPTY,
    ADMIN_REMOVE_PROMPT,
    ADMIN_REMOVED,
    INVALID_USER_ID,
    SUPER_ONLY,
    audit_log,
    error_logs,
    manage_admins,
    security,
)
import trading_bot.storage.database as dbmod

router = Router()


async def _render(callback: CallbackQuery) -> None:
    stats = await analytics_service.security_stats()
    await callback.message.edit_text(
        security(stats["failed"], stats["rate_limits"], stats["audit"]),
        reply_markup=security_kb(),
    )


@router.callback_query(F.data == CB_ADMIN_SECURITY)
async def security_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


@router.callback_query(F.data == CB_ADMIN_SEC_AUDIT)
async def audit_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    logs = await dbmod.db.list_audit_logs(20)
    await callback.message.edit_text(audit_log(logs), reply_markup=back_to_admin_kb())


@router.callback_query(F.data == CB_ADMIN_SEC_ERRORS)
async def errors_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    events = await dbmod.db.list_security_events(20)
    await callback.message.edit_text(error_logs(events), reply_markup=back_to_admin_kb())


# --- Manage admins --------------------------------------------------------
async def _render_admins(target) -> None:
    rows = await dbmod.db.list_admins()
    env_ids = await all_admin_ids()
    text = manage_admins(rows, env_ids) if rows or env_ids else ADMIN_LIST_EMPTY
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=manage_admins_kb())
    else:
        await target.answer(text, reply_markup=manage_admins_kb())


@router.callback_query(F.data == CB_ADMIN_SEC_ADMINS)
async def admins_screen(callback: CallbackQuery, state: FSMContext):
    if not await is_super_admin(callback.from_user.id):
        await callback.answer(SUPER_ONLY, show_alert=True)
        return
    await state.clear()
    await callback.answer()
    await _render_admins(callback)


@router.callback_query(F.data == CB_ADMIN_ADMIN_ADD)
async def add_admin_start(callback: CallbackQuery, state: FSMContext):
    if not await is_super_admin(callback.from_user.id):
        await callback.answer(SUPER_ONLY, show_alert=True)
        return
    await state.set_state(AdminStates.add_admin)
    await callback.answer()
    await callback.message.edit_text(ADMIN_ADD_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.add_admin)
async def add_admin_value(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer(INVALID_USER_ID)
        return
    user_id = int(raw)
    await dbmod.db.add_admin(user_id, "moderator", added_by=message.from_user.id)
    await audit(message.from_user.id, "added admin", str(user_id), "moderator")
    await state.clear()
    await message.answer(ADMIN_ADDED.format(user_id=user_id, role="moderator"))
    await _render_admins(message)


@router.callback_query(F.data.startswith(CB_ADMIN_ADMIN_REMOVE))
async def remove_admin(callback: CallbackQuery, state: FSMContext):
    if not await is_super_admin(callback.from_user.id):
        await callback.answer(SUPER_ONLY, show_alert=True)
        return

    raw = callback.data.split(":")[-1]
    if raw == "list":
        await state.clear()
        await callback.answer()
        rows = await dbmod.db.list_admins()
        if not rows:
            await callback.message.edit_text(ADMIN_LIST_EMPTY, reply_markup=manage_admins_kb())
            return
        await callback.message.edit_text(
            ADMIN_REMOVE_PROMPT, reply_markup=remove_admin_kb(rows)
        )
        return

    target_id = int(raw)
    await dbmod.db.remove_admin(target_id)
    await audit(callback.from_user.id, "removed admin", str(target_id))
    await callback.answer("Removed")
    await _render_admins(callback)
