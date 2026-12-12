"""📊 Analytics & Volume — 24h / 7d / all-time + CSV export."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery

from trading_bot.admin.menus import (
    CB_ADMIN_ANALYTICS,
    CB_ADMIN_EXPORT_CSV,
    analytics_kb,
)
from trading_bot.admin.services import analytics as analytics_service
from trading_bot.admin.texts import analytics

router = Router()


async def _render(callback: CallbackQuery) -> None:
    stats = await analytics_service.analytics()
    top = await analytics_service.top_tokens(24, 3)
    await callback.message.edit_text(analytics(stats, top), reply_markup=analytics_kb())


@router.callback_query(F.data == CB_ADMIN_ANALYTICS)
async def analytics_screen(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    await _render(callback)


@router.callback_query(F.data == CB_ADMIN_EXPORT_CSV)
async def export_csv(callback: CallbackQuery):
    await callback.answer("📥 Preparing CSV…")
    csv = await analytics_service.csv_report()
    file = BufferedInputFile(csv.encode("utf-8"), filename="fomo_analytics.csv")
    await callback.message.answer_document(file, caption="📊 Analytics report")