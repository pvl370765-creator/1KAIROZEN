"""Financial goals service."""

from typing import Any, Optional, Sequence
from app.database.models import Goal
from app.database.repository import FinanceRepository
from app.utils.formatters import format_currency, render_progress_bar


class GoalService:
    """Service for handling savings goals and tracking progress."""

    def __init__(self, repository: FinanceRepository) -> None:
        self.repo = repository

    async def create_goal(
        self,
        telegram_id: int,
        name: str,
        target_amount: float,
        current_amount: float = 0.0,
        deadline: Optional[str] = None,
    ) -> Goal:
        """Create a new savings goal."""
        return await self.repo.create_goal(
            telegram_id=telegram_id,
            name=name,
            target_amount=target_amount,
            current_amount=current_amount,
            deadline=deadline,
        )

    async def get_all_goals(self, telegram_id: int) -> Sequence[Goal]:
        """Fetch all goals for user."""
        return await self.repo.get_goals(telegram_id)

    async def get_goal(self, telegram_id: int, goal_id: int) -> Optional[Goal]:
        """Get single goal."""
        return await self.repo.get_goal_by_id(telegram_id, goal_id)

    async def top_up_goal(self, telegram_id: int, goal_id: int, amount: float) -> Optional[Goal]:
        """Add funds to goal."""
        return await self.repo.add_to_goal(telegram_id, goal_id, amount)

    async def delete_goal(self, telegram_id: int, goal_id: int) -> bool:
        """Delete goal."""
        return await self.repo.delete_goal(telegram_id, goal_id)

    def format_goal_card(self, goal: Goal) -> str:
        """Format detailed visual goal status card."""
        currency = goal.currency
        percent = (goal.current_amount / goal.target_amount) * 100 if goal.target_amount > 0 else 0
        remaining = max(goal.target_amount - goal.current_amount, 0.0)
        bar = render_progress_bar(goal.current_amount, goal.target_amount)

        deadline_str = f"\n📅 Срок: {goal.deadline}" if goal.deadline else ""

        is_completed = goal.current_amount >= goal.target_amount
        status_icon = "🎉 ЦЕЛЬ ДОСТИГНУТА!" if is_completed else "🎯 В процессе"

        return (
            f"🎯 **{goal.name}**\n\n"
            f"💰 Цель: {format_currency(goal.target_amount, currency)}\n"
            f"💵 Накоплено: {format_currency(goal.current_amount, currency)}\n"
            f"⏳ Осталось: {format_currency(remaining, currency)}\n"
            f"{bar}\n"
            f"{status_icon}{deadline_str}"
        )
