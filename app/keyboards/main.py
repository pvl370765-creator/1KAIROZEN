"""Main persistent reply and navigation keyboards."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Primary reply keyboard with all essential shortcuts."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="💰 Добавить расход"),
                KeyboardButton(text="📊 Статистика"),
            ],
            [
                KeyboardButton(text="📅 Сегодня"),
                KeyboardButton(text="📆 Этот месяц"),
            ],
            [
                KeyboardButton(text="🎯 Бюджет"),
                KeyboardButton(text="💡 AI-анализ"),
            ],
            [
                KeyboardButton(text="🏆 Цели"),
                KeyboardButton(text="🧾 Последние расходы"),
            ],
            [
                KeyboardButton(text="⚙️ Настройки"),
            ],
        ],
        resize_keyboard=True,
        persistent=True,
    )


def get_start_keyboard() -> InlineKeyboardMarkup:
    """Welcome inline keyboard for initial start message."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💰 Добавить первый расход",
                    callback_data="cmd_add_expense",
                )
            ]
        ]
    )


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Keyboard with a single cancel button."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def get_inline_cancel_keyboard(callback_data: str = "cancel_action") -> InlineKeyboardMarkup:
    """Inline keyboard with a cancel button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data=callback_data)]
        ]
    )
