"""Keyboards for expense creation, editing, and category selection."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def get_categories_keyboard(
    categories: list[dict[str, str]],
    action_prefix: str = "cat_select",
    page: int = 0,
    page_size: int = 12,
) -> InlineKeyboardMarkup:
    """Build grid of category buttons."""
    total = len(categories)
    start_idx = page * page_size
    end_idx = min(start_idx + page_size, total)
    current_page_cats = categories[start_idx:end_idx]

    keyboard: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for cat in current_page_cats:
        btn_text = f"{cat['emoji']} {cat['name']}"
        # Callback data contains category name (safe truncated)
        cb_data = f"{action_prefix}:{cat['name'][:25]}"
        row.append(InlineKeyboardButton(text=btn_text, callback_data=cb_data))
        if len(row) == 2:
            keyboard.append(row)
            row = []

    if row:
        keyboard.append(row)

    # Navigation if multiple pages
    nav_row: list[InlineKeyboardButton] = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"{action_prefix}_page:{page - 1}"))
    if end_idx < total:
        nav_row.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"{action_prefix}_page:{page + 1}"))
    if nav_row:
        keyboard.append(nav_row)

    keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_expense_actions_keyboard(expense_id: int) -> InlineKeyboardMarkup:
    """Action buttons shown right after adding an expense or viewing details."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔁 Повторить", callback_data=f"exp_repeat:{expense_id}"),
                InlineKeyboardButton(text="✏️ Изменить", callback_data=f"exp_edit:{expense_id}"),
                InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"exp_del_ask:{expense_id}"),
            ]
        ]
    )


def get_delete_confirm_keyboard(expense_id: int) -> InlineKeyboardMarkup:
    """Delete confirmation inline keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"exp_del_confirm:{expense_id}"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action"),
            ]
        ]
    )


def get_expense_edit_keyboard(expense_id: int) -> InlineKeyboardMarkup:
    """Options for editing an expense."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💰 Сумма", callback_data=f"edit_field:amount:{expense_id}"),
                InlineKeyboardButton(text="📂 Категория", callback_data=f"edit_field:category:{expense_id}"),
            ],
            [
                InlineKeyboardButton(text="📝 Описание", callback_data=f"edit_field:desc:{expense_id}"),
            ],
            [
                InlineKeyboardButton(text="⬅️ Назад", callback_data="cancel_action"),
            ],
        ]
    )
