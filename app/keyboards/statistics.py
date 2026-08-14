"""Keyboards for statistics and period selection."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def get_statistics_keyboard() -> InlineKeyboardMarkup:
    """Navigation for statistics periods and actions."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📅 Сегодня", callback_data="stats_period:today"),
                InlineKeyboardButton(text="🗓️ 7 дней", callback_data="stats_period:week"),
            ],
            [
                InlineKeyboardButton(text="📆 Этот месяц", callback_data="stats_period:this_month"),
                InlineKeyboardButton(text="📊 Прошлый месяц", callback_data="stats_period:last_month"),
            ],
            [
                InlineKeyboardButton(text="📈 Сравнить с прошлым месяцем", callback_data="stats_period:compare"),
            ],
            [
                InlineKeyboardButton(text="💡 AI-анализ", callback_data="stats_action:ai_analysis"),
                InlineKeyboardButton(text="📤 Экспорт в CSV", callback_data="stats_action:export_csv"),
            ],
        ]
    )
