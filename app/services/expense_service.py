"""Expense orchestration service."""

import calendar
from datetime import date, datetime
from typing import Any, Optional
from app.database.models import Expense
from app.database.repository import FinanceRepository
from app.services.budget_service import BudgetService
from app.utils.formatters import (
    format_amount,
    format_category_with_emoji,
    format_currency,
)


class ExpenseService:
    """Service for recording, managing, and confirming expenses."""

    def __init__(self, repository: FinanceRepository) -> None:
        self.repo = repository
        self.budget_service = BudgetService(repository)

    async def record_expense(
        self,
        telegram_id: int,
        amount: float,
        category: str,
        description: Optional[str] = None,
        expense_date: Optional[date] = None,
    ) -> tuple[Expense, str]:
        """
        Save expense in database and format user-facing confirmation message
        with today's total and budget warnings if applicable.
        """
        user = await self.repo.get_or_create_user(telegram_id)
        exp_date = expense_date or date.today()

        expense = await self.repo.add_expense(
            telegram_id=telegram_id,
            amount=amount,
            category=category,
            description=description,
            expense_date=exp_date,
            currency=user.currency,
        )

        # Get today's total
        today_expenses = await self.repo.get_expenses_between_dates(telegram_id, exp_date, exp_date)
        today_total = sum(e.amount for e in today_expenses)

        # Get categories for emoji resolution
        categories = await self.repo.get_all_categories_for_user(telegram_id)
        formatted_cat = format_category_with_emoji(category, categories)

        msg_lines = [
            "✅ **Расход добавлен**\n",
            f"{formatted_cat}",
            f"💰 **{format_currency(expense.amount, expense.currency)}**",
        ]

        if description and description.lower() != category.lower():
            msg_lines.append(f"📝 {description}")

        msg_lines.append(f"\n📊 Сегодня потрачено: **{format_currency(today_total, expense.currency)}**")

        # Check budget alert for this month
        current_month = exp_date.strftime("%Y-%m")
        budget_info = await self.budget_service.get_budget_status(telegram_id, current_month)

        if budget_info["has_budget"]:
            if budget_info["status"] == "exceeded":
                overrun = budget_info["spent_amount"] - budget_info["budget_amount"]
                msg_lines.append(
                    f"\n🚨 **Бюджет превышен!**\n"
                    f"План: {format_currency(budget_info['budget_amount'], expense.currency)}\n"
                    f"Потрачено: {format_currency(budget_info['spent_amount'], expense.currency)}\n"
                    f"Перерасход: **{format_currency(overrun, expense.currency)}**"
                )
            elif budget_info["status"] == "warning":
                msg_lines.append(
                    f"\n⚠️ **Внимание!**\n"
                    f"Ты уже потратил {int(budget_info['percent_used'])}% месячного бюджета.\n"
                    f"Осталось: **{format_currency(budget_info['remaining'], expense.currency)}**"
                )

        confirmation_text = "\n".join(msg_lines)
        return expense, confirmation_text

    async def repeat_expense(self, telegram_id: int, expense_id: int) -> Optional[tuple[Expense, str]]:
        """Duplicate an existing expense with today's date."""
        original = await self.repo.get_expense_by_id(telegram_id, expense_id)
        if not original:
            return None

        return await self.record_expense(
            telegram_id=telegram_id,
            amount=original.amount,
            category=original.category,
            description=original.description,
            expense_date=date.today(),
        )
