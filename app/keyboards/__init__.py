"""Keyboards package."""

from app.keyboards.expenses import (
    get_categories_keyboard,
    get_delete_confirm_keyboard,
    get_expense_actions_keyboard,
    get_expense_edit_keyboard,
)
from app.keyboards.goals import (
    get_goal_actions_keyboard,
    get_goal_delete_confirm_keyboard,
    get_goals_list_keyboard,
)
from app.keyboards.main import (
    get_cancel_keyboard,
    get_inline_cancel_keyboard,
    get_main_keyboard,
    get_start_keyboard,
)
from app.keyboards.statistics import get_statistics_keyboard

__all__ = [
    "get_main_keyboard",
    "get_start_keyboard",
    "get_cancel_keyboard",
    "get_inline_cancel_keyboard",
    "get_categories_keyboard",
    "get_expense_actions_keyboard",
    "get_delete_confirm_keyboard",
    "get_expense_edit_keyboard",
    "get_statistics_keyboard",
    "get_goals_list_keyboard",
    "get_goal_actions_keyboard",
    "get_goal_delete_confirm_keyboard",
]
