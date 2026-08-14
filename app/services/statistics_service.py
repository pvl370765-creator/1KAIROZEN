"""Service for computing financial statistics, category breakdowns, and monthly comparisons."""

import calendar
from datetime import date, datetime, timedelta
from typing import Any, Sequence
from app.database.models import Expense
from app.database.repository import FinanceRepository
from app.utils.formatters import (
    format_amount,
    format_category_with_emoji,
    format_currency,
    format_month_ru,
    render_progress_bar,
)


class StatisticsService:
    """Service providing aggregate analytics for user expenses."""

    def __init__(self, repository: FinanceRepository) -> None:
        self.repo = repository

    async def get_today_summary(self, telegram_id: int) -> dict[str, Any]:
        """Calculate statistics for today."""
        today = date.today()
        expenses = await self.repo.get_expenses_between_dates(telegram_id, today, today)
        user = await self.repo.get_or_create_user(telegram_id)
        categories = await self.repo.get_all_categories_for_user(telegram_id)

        total_amount = sum(e.amount for e in expenses)
        by_category: dict[str, float] = {}
        for e in expenses:
            by_category[e.category] = by_category.get(e.category, 0.0) + e.amount

        # Sort categories by descending total
        sorted_cats = sorted(by_category.items(), key=lambda x: x[1], reverse=True)

        return {
            "date": today,
            "total_amount": total_amount,
            "currency": user.currency,
            "count": len(expenses),
            "categories": sorted_cats,
            "raw_categories": categories,
        }

    async def get_period_summary(
        self, telegram_id: int, start_date: date, end_date: date
    ) -> dict[str, Any]:
        """Calculate aggregated metrics for arbitrary date range."""
        expenses = await self.repo.get_expenses_between_dates(telegram_id, start_date, end_date)
        user = await self.repo.get_or_create_user(telegram_id)
        categories = await self.repo.get_all_categories_for_user(telegram_id)

        total_amount = sum(e.amount for e in expenses)
        count = len(expenses)

        # Category aggregation
        by_category: dict[str, float] = {}
        unique_days: set[date] = set()
        max_expense: float = 0.0
        min_expense: float = float("inf") if count > 0 else 0.0

        for e in expenses:
            by_category[e.category] = by_category.get(e.category, 0.0) + e.amount
            unique_days.add(e.expense_date)
            if e.amount > max_expense:
                max_expense = e.amount
            if e.amount < min_expense:
                min_expense = e.amount

        if min_expense == float("inf"):
            min_expense = 0.0

        days_count = len(unique_days) or 1
        avg_per_day = total_amount / days_count if count > 0 else 0.0
        avg_per_expense = total_amount / count if count > 0 else 0.0

        sorted_cats = sorted(by_category.items(), key=lambda x: x[1], reverse=True)
        top_cat = sorted_cats[0] if sorted_cats else None
        cheapest_cat = sorted_cats[-1] if sorted_cats else None

        return {
            "start_date": start_date,
            "end_date": end_date,
            "total_amount": total_amount,
            "currency": user.currency,
            "count": count,
            "days_with_expenses": len(unique_days),
            "avg_per_day": avg_per_day,
            "avg_per_expense": avg_per_expense,
            "max_expense": max_expense,
            "min_expense": min_expense,
            "top_category": top_cat,
            "cheapest_category": cheapest_cat,
            "categories_breakdown": sorted_cats,
            "raw_categories": categories,
        }

    async def get_month_summary(self, telegram_id: int, year: int, month: int) -> dict[str, Any]:
        """Calculate full month statistics."""
        _, last_day = calendar.monthrange(year, month)
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)

        summary = await self.get_period_summary(telegram_id, start_date, end_date)
        month_str = f"{year:04d}-{month:02d}"
        budget = await self.repo.get_budget(telegram_id, month_str)

        summary["month_str"] = month_str
        summary["budget"] = budget.amount if budget else None

        # Compare with previous month
        prev_month = 12 if month == 1 else month - 1
        prev_year = year - 1 if month == 1 else year
        _, prev_last_day = calendar.monthrange(prev_year, prev_month)
        prev_start = date(prev_year, prev_month, 1)
        prev_end = date(prev_year, prev_month, prev_last_day)

        prev_expenses = await self.repo.get_expenses_between_dates(telegram_id, prev_start, prev_end)
        prev_total = sum(e.amount for e in prev_expenses)
        summary["prev_month_total"] = prev_total

        if prev_total > 0:
            diff_pct = ((summary["total_amount"] - prev_total) / prev_total) * 100
            diff_amount = summary["total_amount"] - prev_total
            summary["diff_percent"] = diff_pct
            summary["diff_amount"] = diff_amount
        else:
            summary["diff_percent"] = None
            summary["diff_amount"] = None

        return summary

    async def get_month_comparison(self, telegram_id: int, year: int, month: int) -> dict[str, Any]:
        """Detailed side-by-side comparison between this month and previous month."""
        cur_summary = await self.get_month_summary(telegram_id, year, month)

        prev_month = 12 if month == 1 else month - 1
        prev_year = year - 1 if month == 1 else year
        prev_summary = await self.get_month_summary(telegram_id, prev_year, prev_month)

        cur_cats = dict(cur_summary["categories_breakdown"])
        prev_cats = dict(prev_summary["categories_breakdown"])
        all_cat_names = set(cur_cats.keys()).union(set(prev_cats.keys()))

        cat_comparisons: list[dict[str, Any]] = []
        for cat in all_cat_names:
            c_val = cur_cats.get(cat, 0.0)
            p_val = prev_cats.get(cat, 0.0)
            if p_val > 0:
                pct_change = ((c_val - p_val) / p_val) * 100
            elif c_val > 0:
                pct_change = 100.0
            else:
                pct_change = 0.0

            cat_comparisons.append({
                "name": cat,
                "current": c_val,
                "previous": p_val,
                "diff": c_val - p_val,
                "pct_change": pct_change,
            })

        # Sort by largest absolute spending this month
        cat_comparisons.sort(key=lambda x: x["current"], reverse=True)

        return {
            "current_month_str": cur_summary["month_str"],
            "previous_month_str": prev_summary["month_str"],
            "current_total": cur_summary["total_amount"],
            "previous_total": prev_summary["total_amount"],
            "diff_amount": cur_summary["total_amount"] - prev_summary["total_amount"],
            "diff_percent": cur_summary.get("diff_percent"),
            "currency": cur_summary["currency"],
            "categories": cat_comparisons,
            "raw_categories": cur_summary["raw_categories"],
        }
