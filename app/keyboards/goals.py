"""Keyboards for financial goals and settings."""

from typing import Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from app.database.models import Goal


def get_goals_list_keyboard(goals: Sequence[Goal]) -> InlineKeyboardMarkup:
    """Build list of user's goals with an 'Add Goal' button."""
    keyboard: list[list[InlineKeyboardButton]] = []

    for goal in goals:
        btn_text = f"🎯 {goal.name} ({int(goal.current_amount)}/{int(goal.target_amount)} {goal.currency})"
        keyboard.append([InlineKeyboardButton(text=btn_text, callback_data=f"goal_view:{goal.id}")])

    keyboard.append([InlineKeyboardButton(text="➕ Создать новую цель", callback_data="goal_create_new")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_goal_actions_keyboard(goal_id: int) -> InlineKeyboardMarkup:
    """Actions for a specific goal."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Пополнить цель", callback_data=f"goal_topup:{goal_id}"),
                InlineKeyboardButton(text="🗑️ Удалить цель", callback_data=f"goal_del_ask:{goal_id}"),
            ],
            [
                InlineKeyboardButton(text="⬅️ Все цели", callback_data="goal_list_back"),
            ],
        ]
    )


def get_goal_delete_confirm_keyboard(goal_id: int) -> InlineKeyboardMarkup:
    """Confirmation keyboard for goal deletion."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"goal_del_confirm:{goal_id}"),
                InlineKeyboardButton(text="❌ Отмена", callback_data=f"goal_view:{goal_id}"),
            ]
        ]
    )


def get_settings_keyboard(current_currency: str, notifications_enabled: bool) -> InlineKeyboardMarkup:
    """Main settings menu."""
    notif_text = "🔔 Уведомления: Вкл" if notifications_enabled else "🔕 Уведомления: Выкл"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"💱 Валюта: {current_currency}", callback_data="settings_change_currency"),
            ],
            [
                InlineKeyboardButton(text=notif_text, callback_data="settings_toggle_notif"),
            ],
            [
                InlineKeyboardButton(text="📂 Добавить категорию", callback_data="settings_add_category"),
                InlineKeyboardButton(text="📤 Экспорт CSV", callback_data="stats_action:export_csv"),
            ],
            [
                InlineKeyboardButton(text="🗑️ Удалить мои данные", callback_data="settings_wipe_ask"),
            ],
        ]
    )


def get_currency_keyboard() -> InlineKeyboardMarkup:
    """Currency selection keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="₸ KZT (Казахстанский тенге)", callback_data="set_curr:KZT"),
            ],
            [
                InlineKeyboardButton(text="$ USD (Доллар США)", callback_data="set_curr:USD"),
            ],
            [
                InlineKeyboardButton(text="€ EUR (Евро)", callback_data="set_curr:EUR"),
            ],
            [
                InlineKeyboardButton(text="₽ RUB (Российский рубль)", callback_data="set_curr:RUB"),
            ],
            [
                InlineKeyboardButton(text="⬅️ Назад", callback_data="settings_back"),
            ],
        ]
    )


def get_wipe_confirm_keyboard() -> InlineKeyboardMarkup:
    """Double confirmation for data deletion."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⚠️ ДА, НАВСЕГДА УДАЛИТЬ", callback_data="settings_wipe_confirm"),
            ],
            [
                InlineKeyboardButton(text="❌ Отмена (сохранить данные)", callback_data="settings_back"),
            ],
        ]
    )
