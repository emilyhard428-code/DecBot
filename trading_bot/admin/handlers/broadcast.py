"""ðŸ“¢ Broadcast — compose, preview, confirm, test, history."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.handlers.common import audit
from trading_bot.admin.menus import (
    CB_ADMIN_BCAST_CANCEL,
    CB_ADMIN_BCAST_CONFIRM,
    CB_ADMIN_BCAST_HISTORY,
    CB_ADMIN_BCAST_NEW,
    CB_ADMIN_BCAST_TEST,
    CB_ADMIN_BROADCAST,
    back_to_admin_kb,
    broadcast_kb,
    broadcast_preview_kb,
)
from trading_bot.admin.services import broadcaster
from trading_bot.admin.states import AdminStates
from trading_bot.admin.texts import (
    BROADCAST_PREVIEW,
    BROADCAST_PROMPT,
    BROADCAST_REPORT,
    BROADCAST_SENDING,
    BROADCAST_TEST_SENT,
    broadcast_center,
    broadcast_history,
)
import trading_bot.storage.database as dbmod

router = Router()

# in-flight broadcast payloads keyed by admin id
_pending: dict = {}


async def _render(callback: CallbackQuery) -> None:
    count = await dbmod.db.count_active_users(24)
    await callback.message.edit_text(
        broadcast_center(count), reply_markup=broadcast_kb()
    )


@router.callback_query(F.data == CB_ADMIN_BROADCAST)
async def broadcast_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


@router.callback_query(F.data == CB_ADMIN_BCAST_NEW)
async def broadcast_new(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.broadcast)
    _pending.pop(callback.from_user.id, None)
    await callback.answer()
    await callback.message.edit_text(BROADCAST_PROMPT, reply_markup=back_to_admin_kb())


@router.message(AdminStates.broadcast)
async def broadcast_content(message: Message, state: FSMContext):
    payload = {
        "text": message.text or message.caption,
        "photo": message.photo[-1].file_id if message.photo else None,
        "entities": message.entities or message.caption_entities,
    }
    if not payload["text"] and not payload["photo"]:
        await message.answer("âŒ Send text or a photo to broadcast.")
        return

    _pending[message.from_user.id] = payload
    await state.set_state(AdminStates.broadcast_preview)

    count = await dbmod.db.count_active_users(24)
    preview = BROADCAST_PREVIEW.format(count=count)
    body = payload["text"] or "[Photo]"
    await message.answer(
        f"{preview}\n\n**Preview:**\n{body}",
        reply_markup=broadcast_preview_kb(),
    )


@router.callback_query(F.data == CB_ADMIN_BCAST_CANCEL)
async def broadcast_cancel(callback: CallbackQuery, state: FSMContext):
    _pending.pop(callback.from_user.id, None)
    await state.clear()
    await callback.answer("Cancelled")
    await _render(callback)


@router.callback_query(F.data == CB_ADMIN_BCAST_TEST)
async def broadcast_test(callback: CallbackQuery):
    payload = _pending.get(callback.from_user.id)
    await callback.answer()
    if not payload:
        await callback.message.answer(
            "Nothing to test yet — use `ðŸ“ New Broadcast` first."
        )
        return
    ok = await broadcaster.send_test(
        callback.bot, callback.from_user.id,
        payload["text"], photo=payload["photo"],
    )
    await callback.message.answer(BROADCAST_TEST_SENT if ok else "âŒ Test failed.")


@router.callback_query(F.data == CB_ADMIN_BCAST_CONFIRM)
async def broadcast_confirm(callback: CallbackQuery, state: FSMContext):
    payload = _pending.pop(callback.from_user.id, None)
    await state.clear()
    await callback.answer("ðŸ“¤ Sendingâ€¦")

    if not payload:
        await callback.message.answer("âŒ Nothing to send. Start a new broadcast.")
        return

    await callback.message.answer(BROADCAST_SENDING)
    result = await broadcaster.send_broadcast(
        callback.bot, callback.from_user.id,
        payload["text"], photo=payload["photo"],
    )
    await audit(
        callback.from_user.id, "sent broadcast",
        None, f"to {result['total']} users",
    )
    await callback.message.answer(
        BROADCAST_REPORT.format(sent=result["sent"], failed=result["failed"]),
        reply_markup=broadcast_kb(),
    )


@router.callback_query(F.data == CB_ADMIN_BCAST_HISTORY)
async def broadcast_history_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    rows = await dbmod.db.list_broadcasts(10)
    await callback.message.edit_text(
        broadcast_history(rows), reply_markup=broadcast_kb()
    )
