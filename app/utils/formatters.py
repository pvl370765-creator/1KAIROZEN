"""Formatting functions for currencies, numbers, dates, charts, and CSV files."""

import csv
import io
from datetime import date, datetime
from typing import Sequence
from app.config import settings
from app.database.models import Expense

MONTHS_RU = {
    1: "январь",
    2: "февраль",
    3: "март",
    4: "апрель",
    5: "май",
    6: "июнь",
    7: "июль",
    8: "август",
    9: "сентябрь",
    10: "октябрь",
    11: "ноябрь",
    12: "декабрь",
}

MONTHS_RU_GENITIVE = {
    1: "января",
    2: "февраля",
    3: "марта",
    4: "апреля",
    5: "мая",
    6: "июня",
    7: "июля",
    8: "августа",
    9: "сентября",
    10: "октября",
    11: "ноября",
    12: "декабря",
}


def get_currency_symbol(currency: str) -> str:
    """Get currency symbol by ISO code."""
    return settings.CURRENCY_SYMBOLS.get(currency.upper(), currency.upper())


def format_amount(amount: float) -> str:
    """Format float amount with space as thousand separator."""
    if amount == int(amount):
        return f"{int(amount):,}".replace(",", " ")
    return f"{amount:,.2f}".replace(",", " ")


def format_currency(amount: float, currency: str = "KZT") -> str:
    """Format amount with currency symbol, e.g. '2 500 ₸' or '$ 12.50'."""
    sym = get_currency_symbol(currency)
    formatted_num = format_amount(amount)
    if currency.upper() in ["USD", "EUR"]:
        return f"{sym}{formatted_num}"
    return f"{formatted_num} {sym}"


def render_progress_bar(current: float, target: float, length: int = 10) -> str:
    """Render text-based progress bar, e.g. '████░░░░░░ 40%'."""
    if target <= 0:
        return "░" * length + " 0%"
    percent = min(max(current / target, 0.0), 2.0)  # Allow up to 200%
    fill_count = min(int(round(percent * length)), length)
    empty_count = length - fill_count
    bar = "█" * fill_count + "░" * empty_count
    return f"{bar} {int(percent * 100)}%"


def format_date_ru(d: date) -> str:
    """Format date in Russian, e.g. '14 августа 2026'."""
    month_name = MONTHS_RU_GENITIVE.get(d.month, "")
    return f"{d.day} {month_name} {d.year}"


def format_month_ru(month_str: str) -> str:
    """Format YYYY-MM into Russian title, e.g. '2026-08' -> 'Август 2026'."""
    try:
        parts = month_str.split("-")
        year = parts[0]
        month_idx = int(parts[1])
        name = MONTHS_RU.get(month_idx, "").capitalize()
        return f"{name} {year}"
    except Exception:
        return month_str


def format_category_with_emoji(category_name: str, categories_list: list[dict[str, str]]) -> str:
    """Find emoji for category name and format as '🍔 Еда'."""
    cat_lower = category_name.strip().lower()
    for cat in categories_list:
        if cat["name"].lower() == cat_lower:
            return f"{cat['emoji']} {cat['name']}"
    return f"📦 {category_name}"


def generate_expenses_csv(expenses: Sequence[Expense], currency_symbol: str = "₸") -> bytes:
    """Generate in-memory CSV file of user expenses."""
    output = io.StringIO()
    # Write UTF-8 BOM for Excel compatibility
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["Дата", "Категория", "Сумма", "Валюта", "Описание"])

    for exp in expenses:
        writer.writerow([
            exp.expense_date.strftime("%Y-%m-%d"),
            exp.category,
            f"{exp.amount:.2f}",
            exp.currency,
            exp.description or "",
        ])

    return output.getvalue().encode("utf-8")
