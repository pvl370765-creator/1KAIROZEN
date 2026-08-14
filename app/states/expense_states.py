"""FSM State groups for multi-step dialogues."""

from aiogram.fsm.state import State, StatesGroup


class ExpenseStates(StatesGroup):
    """States for adding and editing expenses."""
    waiting_for_expense_text = State()
    waiting_for_category_choice = State()
    waiting_for_edit_amount = State()
    waiting_for_edit_description = State()


class BudgetStates(StatesGroup):
    """States for setting monthly budget."""
    waiting_for_budget_amount = State()


class GoalStates(StatesGroup):
    """States for financial goals."""
    waiting_for_goal_name = State()
    waiting_for_goal_target = State()
    waiting_for_goal_deadline = State()
    waiting_for_goal_topup = State()


class CategoryStates(StatesGroup):
    """States for custom categories."""
    waiting_for_category_name = State()
    waiting_for_category_emoji = State()


class SettingsStates(StatesGroup):
    """States for user settings."""
    waiting_for_currency_choice = State()
