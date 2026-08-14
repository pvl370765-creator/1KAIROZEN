"""Database repository implementing strictly isolated data access by telegram_id."""

import logging
from datetime import date, datetime
from typing import Optional, Sequence
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database.models import Budget, Category, Expense, Goal, User

logger = logging.getLogger(__name__)


class FinanceRepository:
    """Repository for all database queries with per-user data isolation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------ USER METHODS ------------------

    async def get_or_create_user(
        self,
        telegram_id: int,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
    ) -> User:
        """Fetch user by telegram_id or create if not exists."""
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()

        if user is None:
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                currency=settings.DEFAULT_CURRENCY,
                notifications_enabled=True,
            )
            self.session.add(user)
            await self.session.commit()
            await self.session.refresh(user)
            logger.info(f"Created new user with telegram_id={telegram_id}")
        else:
            # Update username/first_name if changed
            updated = False
            if username and user.username != username:
                user.username = username
                updated = True
            if first_name and user.first_name != first_name:
                user.first_name = first_name
                updated = True
            if updated:
                await self.session.commit()

        return user

    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        """Fetch user by telegram_id."""
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_user_currency(self, telegram_id: int, currency: str) -> bool:
        """Update user default currency."""
        stmt = update(User).where(User.telegram_id == telegram_id).values(currency=currency)
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.rowcount > 0

    async def toggle_user_notifications(self, telegram_id: int, enabled: bool) -> bool:
        """Toggle notifications for user."""
        stmt = update(User).where(User.telegram_id == telegram_id).values(notifications_enabled=enabled)
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.rowcount > 0

    async def delete_all_user_data(self, telegram_id: int) -> bool:
        """Completely wipe all data for a specific user."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return False

        # Cascade deletes will remove expenses, budgets, goals, custom categories
        await self.session.delete(user)
        await self.session.commit()
        logger.warning(f"Deleted all data for user telegram_id={telegram_id}")
        return True

    # ------------------ CATEGORY METHODS ------------------

    async def get_all_categories_for_user(self, telegram_id: int) -> list[dict[str, str]]:
        """Get standard categories merged with user's custom categories."""
        user = await self.get_user_by_telegram_id(telegram_id)
        categories: list[dict[str, str]] = [c.copy() for c in settings.DEFAULT_CATEGORIES]

        if user:
            stmt = select(Category).where(Category.user_id == user.id).order_by(Category.name)
            result = await self.session.execute(stmt)
            custom_cats = result.scalars().all()
            for cat in custom_cats:
                categories.append({"name": cat.name, "emoji": cat.emoji})

        return categories

    async def add_custom_category(self, telegram_id: int, name: str, emoji: str = "📦") -> Optional[Category]:
        """Add a custom category for user."""
        user = await self.get_or_create_user(telegram_id)
        # Check if already exists in default or custom
        existing = await self.get_all_categories_for_user(telegram_id)
        if any(c["name"].lower() == name.lower() for c in existing):
            return None

        category = Category(
            user_id=user.id,
            name=name.strip(),
            emoji=emoji.strip() or "📦",
        )
        self.session.add(category)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    # ------------------ EXPENSE METHODS ------------------

    async def add_expense(
        self,
        telegram_id: int,
        amount: float,
        category: str,
        description: Optional[str] = None,
        expense_date: Optional[date] = None,
        currency: Optional[str] = None,
    ) -> Expense:
        """Add a new expense for the specified user."""
        user = await self.get_or_create_user(telegram_id)
        user_currency = currency or user.currency or settings.DEFAULT_CURRENCY
        exp_date = expense_date or date.today()

        expense = Expense(
            user_id=user.id,
            amount=round(float(amount), 2),
            currency=user_currency,
            category=category.strip(),
            description=description.strip() if description else category.strip(),
            expense_date=exp_date,
        )
        self.session.add(expense)
        await self.session.commit()
        await self.session.refresh(expense)
        return expense

    async def get_expense_by_id(self, telegram_id: int, expense_id: int) -> Optional[Expense]:
        """Fetch single expense verifying user ownership."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return None

        stmt = select(Expense).where(Expense.id == expense_id, Expense.user_id == user.id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_recent_expenses(self, telegram_id: int, limit: int = 10, offset: int = 0) -> Sequence[Expense]:
        """Get recent expenses for user sorted by date descending."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return []

        stmt = (
            select(Expense)
            .where(Expense.user_id == user.id)
            .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def delete_expense(self, telegram_id: int, expense_id: int) -> bool:
        """Delete expense by id ensuring user ownership."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return False

        stmt = delete(Expense).where(Expense.id == expense_id, Expense.user_id == user.id)
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.rowcount > 0

    async def update_expense(
        self,
        telegram_id: int,
        expense_id: int,
        amount: Optional[float] = None,
        category: Optional[str] = None,
        description: Optional[str] = None,
        expense_date: Optional[date] = None,
    ) -> Optional[Expense]:
        """Update expense fields."""
        expense = await self.get_expense_by_id(telegram_id, expense_id)
        if not expense:
            return None

        if amount is not None:
            expense.amount = round(float(amount), 2)
        if category is not None:
            expense.category = category.strip()
        if description is not None:
            expense.description = description.strip()
        if expense_date is not None:
            expense.expense_date = expense_date

        await self.session.commit()
        await self.session.refresh(expense)
        return expense

    async def get_expenses_between_dates(
        self, telegram_id: int, start_date: date, end_date: date
    ) -> Sequence[Expense]:
        """Get all expenses within date range for user."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return []

        stmt = (
            select(Expense)
            .where(
                Expense.user_id == user.id,
                Expense.expense_date >= start_date,
                Expense.expense_date <= end_date,
            )
            .order_by(Expense.expense_date.asc(), Expense.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_all_user_expenses(self, telegram_id: int) -> Sequence[Expense]:
        """Get all expenses for export."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return []

        stmt = (
            select(Expense)
            .where(Expense.user_id == user.id)
            .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # ------------------ BUDGET METHODS ------------------

    async def set_budget(self, telegram_id: int, month: str, amount: float, currency: Optional[str] = None) -> Budget:
        """Create or update monthly budget for user."""
        user = await self.get_or_create_user(telegram_id)
        curr = currency or user.currency or settings.DEFAULT_CURRENCY

        stmt = select(Budget).where(Budget.user_id == user.id, Budget.month == month)
        result = await self.session.execute(stmt)
        budget = result.scalar_one_or_none()

        if budget is None:
            budget = Budget(
                user_id=user.id,
                amount=round(float(amount), 2),
                currency=curr,
                month=month,
            )
            self.session.add(budget)
        else:
            budget.amount = round(float(amount), 2)
            budget.currency = curr

        await self.session.commit()
        await self.session.refresh(budget)
        return budget

    async def get_budget(self, telegram_id: int, month: str) -> Optional[Budget]:
        """Get monthly budget for user."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return None

        stmt = select(Budget).where(Budget.user_id == user.id, Budget.month == month)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # ------------------ GOAL METHODS ------------------

    async def create_goal(
        self,
        telegram_id: int,
        name: str,
        target_amount: float,
        current_amount: float = 0.0,
        currency: Optional[str] = None,
        deadline: Optional[str] = None,
    ) -> Goal:
        """Create a financial goal."""
        user = await self.get_or_create_user(telegram_id)
        curr = currency or user.currency or settings.DEFAULT_CURRENCY

        goal = Goal(
            user_id=user.id,
            name=name.strip(),
            target_amount=round(float(target_amount), 2),
            current_amount=round(float(current_amount), 2),
            currency=curr,
            deadline=deadline.strip() if deadline else None,
        )
        self.session.add(goal)
        await self.session.commit()
        await self.session.refresh(goal)
        return goal

    async def get_goals(self, telegram_id: int) -> Sequence[Goal]:
        """Get all goals for user."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return []

        stmt = select(Goal).where(Goal.user_id == user.id).order_by(Goal.created_at.desc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_goal_by_id(self, telegram_id: int, goal_id: int) -> Optional[Goal]:
        """Get goal by id verifying user ownership."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return None

        stmt = select(Goal).where(Goal.id == goal_id, Goal.user_id == user.id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_to_goal(self, telegram_id: int, goal_id: int, amount: float) -> Optional[Goal]:
        """Add amount to goal's current accumulated amount."""
        goal = await self.get_goal_by_id(telegram_id, goal_id)
        if not goal:
            return None

        goal.current_amount = round(goal.current_amount + float(amount), 2)
        await self.session.commit()
        await self.session.refresh(goal)
        return goal

    async def delete_goal(self, telegram_id: int, goal_id: int) -> bool:
        """Delete goal by id."""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user:
            return False

        stmt = delete(Goal).where(Goal.id == goal_id, Goal.user_id == user.id)
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.rowcount > 0
