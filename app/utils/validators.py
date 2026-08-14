"""Validation helper functions."""

import re
from typing import Optional


def validate_amount(amount_raw: float | int | str) -> tuple[bool, Optional[float], Optional[str]]:
    """Validate that amount is a positive number within realistic range."""
    try:
        if isinstance(amount_raw, str):
            # Clean spaces, commas, currency symbols
            cleaned = re.sub(r"[^\d.,]", "", amount_raw.strip())
            cleaned = cleaned.replace(",", ".")
            val = float(cleaned)
        else:
            val = float(amount_raw)

        if val <= 0:
            return False, None, "Сумма должна быть больше нуля."
        if val > 1_000_000_000:
            return False, None, "Слишком большая сумма (максимум 1 000 000 000)."
        return True, round(val, 2), None
    except (ValueError, TypeError):
        return False, None, "Некорректный формат суммы. Укажите число, например: 2500 или 1500.50"


def parse_amount_from_text(text: str) -> Optional[float]:
    """Extract numeric amount from text string if present."""
    match = re.search(r"\b\d+(?:[\s.,]\d{1,2})?\b", text.replace(" ", ""))
    if match:
        success, val, _ = validate_amount(match.group(0))
        if success:
            return val
    return None


def validate_category_name(name: str) -> tuple[bool, Optional[str]]:
    """Validate custom category name."""
    clean_name = name.strip()
    if not clean_name:
        return False, "Название категории не может быть пустым."
    if len(clean_name) > 50:
        return False, "Название категории слишком длинное (максимум 50 символов)."
    return True, None
