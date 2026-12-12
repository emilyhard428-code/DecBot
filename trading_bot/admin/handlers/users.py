"""ðŸ‘¥ Users — management, lookup, detail, ban/unban, history, copy pause."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from trading_bot.admin.handlers.common import audit, cfg_snapshot
from trading_bot.admin.menus import (
    CB_ADMIN_USER_BAN,
    CB_ADMIN_USER_BANNED,
    CB_ADMIN_USER_DETAIL,
    CB_ADMIN_USER_HISTORY,
    CB_ADMIN_USER_LOOKUP,
    CB_ADMIN_USER_PAUSE,
    CB_ADMIN_USER_RECENT,
    CB_ADMIN_USER_UNBAN,
    CB_ADMIN_USERS,
    back_to_admin_kb,
    user_detail_kb,
    users_kb,
)
from trading_bot.admin.states import AdminStates
from trading_bot.admin.texts import (
    banned_list,
    lookup_found,
    lookup_not_found,
    lookup_prompt,
    lookup_results_kb,
    recent_users,
    user_detail,
    user_history,
    users,
)
from trading_bot.admin.services import analytics as analytics_service
from trading_bot.dependencies import dex
import trading_bot.storage.database as dbmod

router = Router()


async def _render_users(target) -> None:
    stats = await analytics_service.user_stats()
    text = users(await cfg_snapshot(), stats)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=users_kb())
    else:
        await target.answer(text, reply_markup=users_kb())


@router.callback_query(F.data == CB_ADMIN_USERS)
async def users_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render_users(callback)


# --- Lookup ---------------------------------------------------------------
@router.callback_query(F.data == CB_ADMIN_USER_LOOKUP)
async def lookup_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.lookup)
    await callback.answer()
    await callback.message.edit_text(lookup_prompt(), reply_markup=back_to_admin_kb())


@router.message(AdminStates.lookup)
async def lookup_value(message: Message, state: FSMContext):
    term = (message.text or "").strip()
    matches = await dbmod.db.find_users(term)
    await state.clear()
    if not matches:
        await message.answer(lookup_not_found(term), reply_markup=back_to_admin_kb())
        return
    await audit(message.from_user.id, "lookup_user", term, f"{len(matches)} match(es)")
    await message.answer(lookup_found(matches), reply_markup=lookup_results_kb(matches))


@router.callback_query(F.data == CB_ADMIN_USER_RECENT)
async def recent(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    rows = await dbmod.db.list_users(15)
    await callback.message.edit_text(recent_users(rows), reply_markup=back_to_admin_kb())


@router.callback_query(F.data == CB_ADMIN_USER_BANNED)
async def banned(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    rows = await dbmod.db.list_banned()
    await callback.message.edit_text(banned_list(rows), reply_markup=back_to_admin_kb())


# --- Detail ---------------------------------------------------------------
async def _user_info(user_id: int) -> dict:
    sol = await dbmod.db.get_wallet(user_id, "solana")
    evm = await dbmod.db.get_wallet(user_id, "evm")
    if sol:
        sol = dict(sol)
        sol["balance"] = await dex.get_balance("solana", sol["address"])
    if evm:
        evm = dict(evm)
        evm["balance"] = await dex.get_balance("evm", evm["address"])
    return {
        "solana": sol,
        "evm": evm,
        "trades": await dbmod.db.count_trades(user_id),
        "volume": await dbmod.db.user_volume(user_id),
        "copy_targets": await dbmod.db.count_copy_targets(user_id),
    }


async def _render_detail(callback: CallbackQuery, user_id: int) -> None:
    user = await dbmod.db.get_user(user_id)
    if user is None:
        await callback.message.edit_text(
            lookup_not_found(user_id), reply_markup=back_to_admin_kb()
        )
        return
    info = await _user_info(user_id)
    await callback.message.edit_text(
        user_detail(user, info),
        reply_markup=user_detail_kb(
            user_id, bool(user.get("banned")), bool(user.get("copy_paused"))
        ),
    )


@router.callback_query(F.data.startswith(CB_ADMIN_USER_DETAIL))
async def detail(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = int(callback.data.split(":")[-1])
    await callback.answer()
    await _render_detail(callback, user_id)


@router.callback_query(F.data.startswith(CB_ADMIN_USER_BAN))
async def ban(callback: CallbackQuery):
    user_id = int(callback.data.split(":")[-1])
    await dbmod.db.set_banned(user_id, True)
    await audit(callback.from_user.id, "banned user", str(user_id))
    await callback.answer("ðŸš« User banned")
    await _render_detail(callback, user_id)


@router.callback_query(F.data.startswith(CB_ADMIN_USER_UNBAN))
async def unban(callback: CallbackQuery):
    user_id = int(callback.data.split(":")[-1])
    await dbmod.db.set_banned(user_id, False)
    await audit(callback.from_user.id, "unbanned user", str(user_id))
    await callback.answer("âœ… User unbanned")
    await _render_detail(callback, user_id)


@router.callback_query(F.data.startswith(CB_ADMIN_USER_PAUSE))
async def pause_copy(callback: CallbackQuery):
    user_id = int(callback.data.split(":")[-1])
    paused = await dbmod.db.is_copy_paused(user_id)
    await dbmod.db.set_copy_paused(user_id, not paused)
    await audit(
        callback.from_user.id,
        "resumed copy-trades" if paused else "paused copy-trades",
        str(user_id),
    )
    await callback.answer("â–¶ï¸ Resumed" if paused else "â¸ï¸ Paused")
    await _render_detail(callback, user_id)


@router.callback_query(F.data.startswith(CB_ADMIN_USER_HISTORY))
async def history(callback: CallbackQuery):
    user_id = int(callback.data.split(":")[-1])
    await callback.answer()
    trades = await dbmod.db.user_trade_history(user_id, 10)
    await callback.message.edit_text(
        user_history(user_id, trades),
        reply_markup=user_detail_kb(
            user_id,
            bool((await dbmod.db.get_user(user_id) or {}).get("banned")),
            await dbmod.db.is_copy_paused(user_id),
        ),
    )
