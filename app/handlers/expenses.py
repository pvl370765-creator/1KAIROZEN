"""Expense tracking handlers for free-text, button clicks, and inline actions."""

from datetime import date, datetime
from typing import Optional
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.expenses import (
    get_categories_keyboard,
    get_delete_confirm_keyboard,
    get_expense_actions_keyboard,
    get_expense_edit_keyboard,
)
from app.keyboards.main import get_main_keyboard
from app.services.expense_service import ExpenseService
from app.services.parser_service import ParserService
from app.states.expense_states import ExpenseStates
from app.utils.formatters import format_amount, format_category_with_emoji, format_currency, format_date_ru
from app.utils.validators import validate_amount

router = Router(name="expenses")


@router.message(Command("add"))
@router.message(F.text == "💰 Добавить расход")
async def handle_add_expense_prompt(message: Message, state: FSMContext) -> None:
    """Prompt user to enter expense details."""
    await state.set_state(ExpenseStates.waiting_for_expense_text)
    await message.answer(
        "✍️ **Напиши сумму и описание расхода.**\n\n"
        "Например:\n"
        "• `2500 еда`\n"
        "• `купил кофе за 1200`\n"
        "• `такси 1800`\n"
        "• `вчера 3500 продукты`",
    )


@router.message(F.text == "🧾 Последние расходы")
async def handle_recent_expenses(message: Message) -> None:
    """Show list of recent expenses with action controls."""
    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)
        categories = await repo.get_all_categories_for_user(telegram_id)
        recent_expenses = await repo.get_recent_expenses(telegram_id, limit=8)

    if not recent_expenses:
        await message.answer(
            "🧾 У вас пока нет сохранённых расходов.\n\n"
            "Напишите, например: `2500 еда` чтобы добавить первый расход!",
            reply_markup=get_main_keyboard(),
        )
        return

    lines = ["🧾 **Последние расходы:**\n"]
    for idx, exp in enumerate(recent_expenses, start=1):
        cat_str = format_category_with_emoji(exp.category, categories)
        date_str = exp.expense_date.strftime("%d.%m")
        desc_str = f" ({exp.description})" if exp.description and exp.description.lower() != exp.category.lower() else ""
        lines.append(f"{idx}. {cat_str}{desc_str} — **{format_currency(exp.amount, exp.currency)}** `[{date_str}]`")

    lines.append("\n_Выберите расход для изменения или удаления:_")

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for idx, exp in enumerate(recent_expenses, start=1):
        btn_text = f"#{idx} ({int(exp.amount)} {exp.currency})"
        row.append(InlineKeyboardButton(text=btn_text, callback_data=f"exp_view:{exp.id}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    await message.answer("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))


@router.callback_query(F.data.startswith("exp_view:"))
async def handle_view_expense(callback: CallbackQuery) -> None:
    """Show actions for selected expense."""
    expense_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        expense = await repo.get_expense_by_id(telegram_id, expense_id)
        categories = await repo.get_all_categories_for_user(telegram_id)

    if not expense:
        await callback.answer("Расход не найден или был удалён.", show_alert=True)
        return

    await callback.answer()
    cat_str = format_category_with_emoji(expense.category, categories)
    date_str = format_date_ru(expense.expense_date)

    text = (
        f"🧾 **Детали расхода #{expense.id}**\n\n"
        f"📂 Категория: {cat_str}\n"
        f"💰 Сумма: **{format_currency(expense.amount, expense.currency)}**\n"
        f"📝 Описание: {expense.description or '—'}\n"
        f"📅 Дата: {date_str}"
    )

    await callback.message.edit_text(text, reply_markup=get_expense_actions_keyboard(expense.id))


@router.callback_query(F.data.startswith("exp_repeat:"))
async def handle_repeat_expense(callback: CallbackQuery) -> None:
    """Repeat existing expense today."""
    expense_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        expense_service = ExpenseService(repo)
        result = await expense_service.repeat_expense(telegram_id, expense_id)

    if not result:
        await callback.answer("Не удалось повторить расход.", show_alert=True)
        return

    new_expense, confirm_text = result
    await callback.answer("✅ Расход успешно повторён!")
    await callback.message.answer(
        confirm_text,
        reply_markup=get_expense_actions_keyboard(new_expense.id),
    )


@router.callback_query(F.data.startswith("exp_del_ask:"))
async def handle_del_ask(callback: CallbackQuery) -> None:
    """Ask confirmation before deleting expense."""
    expense_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        expense = await repo.get_expense_by_id(telegram_id, expense_id)

    if not expense:
        await callback.answer("Расход не найден.", show_alert=True)
        return

    await callback.answer()
    formatted = format_currency(expense.amount, expense.currency)
    await callback.message.edit_text(
        f"❓ **Удалить расход {formatted} ({expense.category})?**",
        reply_markup=get_delete_confirm_keyboard(expense_id),
    )


@router.callback_query(F.data.startswith("exp_del_confirm:"))
async def handle_del_confirm(callback: CallbackQuery) -> None:
    """Perform confirmed deletion of expense."""
    expense_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        deleted = await repo.delete_expense(telegram_id, expense_id)

    if deleted:
        await callback.answer("🗑️ Расход удалён.")
        await callback.message.edit_text("🗑️ **Расход успешно удалён.**")
    else:
        await callback.answer("Ошибка при удалении.", show_alert=True)


@router.callback_query(F.data.startswith("exp_edit:"))
async def handle_edit_expense_menu(callback: CallbackQuery) -> None:
    """Show options for editing expense."""
    expense_id = int(callback.data.split(":")[1])
    await callback.answer()
    await callback.message.edit_text(
        "✏️ **Что вы хотите изменить в этом расходе?**",
        reply_markup=get_expense_edit_keyboard(expense_id),
    )


@router.callback_query(F.data.startswith("edit_field:"))
async def handle_edit_field_select(callback: CallbackQuery, state: FSMContext) -> None:
    """Handle choice of field to edit (amount, category, desc)."""
    parts = callback.data.split(":")
    field = parts[1]
    expense_id = int(parts[2])

    await callback.answer()
    await state.update_data(editing_expense_id=expense_id)

    if field == "amount":
        await state.set_state(ExpenseStates.waiting_for_edit_amount)
        await callback.message.edit_text("💰 **Введите новую сумму расхода:**")
    elif field == "category":
        telegram_id = callback.from_user.id
        async with async_session_factory() as session:
            repo = FinanceRepository(session)
            categories = await repo.get_all_categories_for_user(telegram_id)
        await callback.message.edit_text(
            "📂 **Выберите новую категорию:**",
            reply_markup=get_categories_keyboard(categories, action_prefix=f"edit_cat:{expense_id}"),
        )
    elif field == "desc":
        await state.set_state(ExpenseStates.waiting_for_edit_description)
        await callback.message.edit_text("📝 **Введите новое описание расхода:**")


@router.message(ExpenseStates.waiting_for_edit_amount)
async def handle_save_edited_amount(message: Message, state: FSMContext) -> None:
    """Save updated amount."""
    data = await state.get_data()
    expense_id = data.get("editing_expense_id")
    await state.clear()

    is_valid, new_amount, err = validate_amount(message.text or "")
    if not is_valid or new_amount is None:
        await message.answer(f"⚠️ {err or 'Некорректная сумма.'}", reply_markup=get_main_keyboard())
        return

    telegram_id = message.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        updated = await repo.update_expense(telegram_id, expense_id, amount=new_amount)

    if updated:
        await message.answer(
            f"✅ Сумма обновлена: **{format_currency(updated.amount, updated.currency)}**",
            reply_markup=get_expense_actions_keyboard(updated.id),
        )
    else:
        await message.answer("⚠️ Не удалось обновить расход.", reply_markup=get_main_keyboard())


@router.callback_query(F.data.startswith("edit_cat:"))
async def handle_save_edited_category(callback: CallbackQuery) -> None:
    """Save updated category."""
    parts = callback.data.split(":")
    expense_id = int(parts[1])
    new_cat = parts[2]
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        updated = await repo.update_expense(telegram_id, expense_id, category=new_cat)

    if updated:
        await callback.answer("Категория обновлена!")
        await callback.message.edit_text(
            f"✅ Категория обновлена: **{updated.category}**",
            reply_markup=get_expense_actions_keyboard(updated.id),
        )
    else:
        await callback.answer("Ошибка при обновлении категории.", show_alert=True)


@router.message(ExpenseStates.waiting_for_edit_description)
async def handle_save_edited_description(message: Message, state: FSMContext) -> None:
    """Save updated description."""
    data = await state.get_data()
    expense_id = data.get("editing_expense_id")
    await state.clear()

    new_desc = (message.text or "").strip()
    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        updated = await repo.update_expense(telegram_id, expense_id, description=new_desc)

    if updated:
        await message.answer(
            f"✅ Описание обновлено: **{updated.description}**",
            reply_markup=get_expense_actions_keyboard(updated.id),
        )
    else:
        await message.answer("⚠️ Не удалось обновить описание.", reply_markup=get_main_keyboard())


@router.callback_query(F.data.startswith("cat_select:"))
async def handle_category_chosen(callback: CallbackQuery, state: FSMContext) -> None:
    """User selected a category for an ambiguous expense."""
    category_name = callback.data.split(":", 1)[1]
    telegram_id = callback.from_user.id

    data = await state.get_data()
    amount = data.get("pending_amount")
    description = data.get("pending_description") or category_name
    date_str = data.get("pending_date")
    await state.clear()

    if not amount:
        await callback.answer("Данные расхода устарели.", show_alert=True)
        return

    exp_date = date.fromisoformat(date_str) if date_str else date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        expense_service = ExpenseService(repo)
        expense, confirm_msg = await expense_service.record_expense(
            telegram_id=telegram_id,
            amount=amount,
            category=category_name,
            description=description,
            expense_date=exp_date,
        )

    await callback.answer("✅ Расход сохранён!")
    await callback.message.edit_text(
        confirm_msg,
        reply_markup=get_expense_actions_keyboard(expense.id),
    )


@router.message(F.text)
async def handle_free_text_expense(message: Message, state: FSMContext) -> None:
    """Process natural language expense input from user."""
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return

    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id, message.from_user.username, message.from_user.first_name)
        categories = await repo.get_all_categories_for_user(telegram_id)
        parser = ParserService()
        parsed = await parser.parse(text, user.currency, categories)

    if not parsed or not parsed.get("is_expense") or parsed.get("amount") is None:
        # Not recognized as expense — guide the user gently
        await message.answer(
            "🤔 Не удалось распознать расход.\n\n"
            "Попробуйте написать, например:\n"
            "• `2500 еда`\n"
            "• `купил кофе за 1200`\n"
            "• `такси 1800`\n\n"
            "_Или нажмите «💰 Добавить расход» в меню._",
            reply_markup=get_main_keyboard(),
        )
        return

    amount = float(parsed["amount"])
    category = parsed.get("category")
    description = parsed.get("description")
    date_str = parsed.get("date") or date.today().strftime("%Y-%m-%d")
    exp_date = date.fromisoformat(date_str)

    if not category or category.lower() in ["не определена", "none", "другое", "расход"] and len(text.split()) <= 2:
        # Category is ambiguous / missing — ask user to choose category
        await state.update_data(
            pending_amount=amount,
            pending_description=description,
            pending_date=date_str,
        )
        await state.set_state(ExpenseStates.waiting_for_category_choice)

        await message.answer(
            f"💰 **Расход: {format_currency(amount, user.currency)}**\n\n"
            "На что потратил? Выбери категорию:",
            reply_markup=get_categories_keyboard(categories),
        )
        return

    # Category is recognized — save immediately
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        expense_service = ExpenseService(repo)
        expense, confirm_msg = await expense_service.record_expense(
            telegram_id=telegram_id,
            amount=amount,
            category=category,
            description=description,
            expense_date=exp_date,
        )

    await state.clear()
    await message.answer(
        confirm_msg,
        reply_markup=get_expense_actions_keyboard(expense.id),
    )
