"""Budget management service."""

import calendar
from datetime import date
from typing import Any, Optional
from app.database.models import Budget
from app.database.repository import FinanceRepository
from app.utils.formatters import format_currency, render_progress_bar


class BudgetService:
    """Service for monthly budget tracking and threshold notifications."""

    def __init__(self, repository: FinanceRepository) -> None:
        self.repo = repository

    async def set_monthly_budget(
        self, telegram_id: int, amount: float, month: Optional[str] = None
    ) -> Budget:
        """Set monthly budget for current or specified month (YYYY-MM)."""
        target_month = month or date.today().strftime("%Y-%m-%d")[:7]
        return await self.repo.set_budget(telegram_id, target_month, amount)

    async def get_budget_status(
        self, telegram_id: int, month: Optional[str] = None
    ) -> dict[str, Any]:
        """Get budget progress, spent amount, remaining amount, and alert status."""
        target_month = month or date.today().strftime("%Y-%m-%d")[:7]
        user = await self.repo.get_or_create_user(telegram_id)
        budget = await self.repo.get_budget(telegram_id, target_month)

        year, m = map(int, target_month.split("-"))
        _, last_day = calendar.monthrange(year, m)
        start_date = date(year, m, 1)
        end_date = date(year, m, last_day)

        expenses = await self.repo.get_expenses_between_dates(telegram_id, start_date, end_date)
        total_spent = sum(e.amount for e in expenses)

        if not budget or budget.amount <= 0:
            return {
                "has_budget": False,
                "month": target_month,
                "budget_amount": 0.0,
                "spent_amount": total_spent,
                "remaining": 0.0,
                "percent_used": 0.0,
                "currency": user.currency,
                "status": "none",
            }

        remaining = budget.amount - total_spent
        percent_used = (total_spent / budget.amount) * 100

        # Status: normal (<80%), warning (>=80% and <=100%), exceeded (>100%)
        if percent_used >= 100.0:
            status = "exceeded"
        elif percent_used >= 80.0:
            status = "warning"
        else:
            status = "normal"

        return {
            "has_budget": True,
            "month": target_month,
            "budget_amount": budget.amount,
            "spent_amount": total_spent,
            "remaining": remaining,
            "percent_used": percent_used,
            "currency": budget.currency or user.currency,
            "status": status,
        }
