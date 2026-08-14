"""Budget management handlers."""

import re
from datetime import date
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.main import get_main_keyboard
from app.services.budget_service import BudgetService
from app.states.expense_states import BudgetStates
from app.utils.formatters import format_currency, format_month_ru, render_progress_bar
from app.utils.validators import validate_amount

router = Router(name="budget")


@router.message(Command("budget"))
@router.message(F.text == "🎯 Бюджет")
async def handle_budget_view(message: Message) -> None:
    """Show current month budget status and progress."""
    telegram_id = message.from_user.id
    now = date.today()
    month_str = now.strftime("%Y-%m")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        budget_service = BudgetService(repo)
        info = await budget_service.get_budget_status(telegram_id, month_str)

    currency = info["currency"]
    month_name = format_month_ru(month_str)

    if not info["has_budget"]:
        text = (
            f"🎯 **Бюджет на {month_name}**\n\n"
            "У вас ещё не установлен лимит бюджета на этот месяц.\n\n"
            f"Сейчас потрачено: **{format_currency(info['spent_amount'], currency)}**\n\n"
            "Установка бюджета поможет контролировать перерасход и получать предупреждения при достижении 80% лимита."
        )
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🎯 Установить бюджет", callback_data="budget_set_prompt")]
            ]
        )
        await message.answer(text, reply_markup=markup)
        return

    progress_bar = render_progress_bar(info["spent_amount"], info["budget_amount"])

    status_note = ""
    if info["status"] == "exceeded":
        overrun = info["spent_amount"] - info["budget_amount"]
        status_note = f"\n\n🚨 **Бюджет превышен на {format_currency(overrun, currency)}!**"
    elif info["status"] == "warning":
        status_note = f"\n\n⚠️ **Внимание:** использовано более 80% бюджета!"

    text = (
        f"🎯 **Бюджет на {month_name}**\n\n"
        f"План: **{format_currency(info['budget_amount'], currency)}**\n"
        f"Потрачено: **{format_currency(info['spent_amount'], currency)}**\n"
        f"Осталось: **{format_currency(info['remaining'], currency)}**\n"
        f"Использовано: **{int(info['percent_used'])}%**\n\n"
        f"{progress_bar}{status_note}"
    )

    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Изменить бюджет", callback_data="budget_set_prompt")]
        ]
    )
    await message.answer(text, reply_markup=markup)


@router.callback_query(F.data == "budget_set_prompt")
async def handle_budget_set_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt user to enter new budget amount."""
    await callback.answer()
    await state.set_state(BudgetStates.waiting_for_budget_amount)
    await callback.message.answer(
        "🎯 **Введите сумму месячного бюджета:**\n\n"
        "Например:\n"
        "• `150000`\n"
        "• `250000.50`\n\n"
        "_Или отправьте «Отмена»._",
    )


@router.message(BudgetStates.waiting_for_budget_amount)
async def handle_budget_save(message: Message, state: FSMContext) -> None:
    """Save user budget."""
    text = (message.text or "").strip()
    is_valid, amount, err = validate_amount(text)
    if not is_valid or amount is None:
        await message.answer(f"⚠️ {err or 'Некорректная сумма.'} Попробуйте ещё раз:")
        return

    await state.clear()
    telegram_id = message.from_user.id
    now = date.today()
    month_str = now.strftime("%Y-%m")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        budget_service = BudgetService(repo)
        budget = await budget_service.set_monthly_budget(telegram_id, amount, month_str)
        info = await budget_service.get_budget_status(telegram_id, month_str)

    month_name = format_month_ru(month_str)
    progress_bar = render_progress_bar(info["spent_amount"], budget.amount)

    await message.answer(
        f"🎯 **Бюджет на {month_name} успешно установлен!**\n\n"
        f"План: **{format_currency(budget.amount, budget.currency)}**\n"
        f"Потрачено: **{format_currency(info['spent_amount'], budget.currency)}**\n"
        f"Осталось: **{format_currency(info['remaining'], budget.currency)}**\n\n"
        f"{progress_bar}",
        reply_markup=get_main_keyboard(),
    )


@router.message(F.text.regexp(r"(?i)^(?:установить\s+)?бюджет\s+(\d+(?:[\s.,]\d+)?)$"))
async def handle_budget_direct_text(message: Message) -> None:
    """Catch direct natural language setting like 'Установить бюджет 150000' or 'бюджет 200000'."""
    match = re.search(r"\d+(?:[\s.,]\d+)?", message.text or "")
    if not match:
        return

    is_valid, amount, _ = validate_amount(match.group(0))
    if not is_valid or amount is None:
        return

    telegram_id = message.from_user.id
    now = date.today()
    month_str = now.strftime("%Y-%m")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        budget_service = BudgetService(repo)
        budget = await budget_service.set_monthly_budget(telegram_id, amount, month_str)
        info = await budget_service.get_budget_status(telegram_id, month_str)

    month_name = format_month_ru(month_str)
    progress_bar = render_progress_bar(info["spent_amount"], budget.amount)

    await message.answer(
        f"🎯 **Бюджет на {month_name} установлен:** {format_currency(budget.amount, budget.currency)}\n\n"
        f"Потрачено: {format_currency(info['spent_amount'], budget.currency)}\n"
        f"Осталось: {format_currency(info['remaining'], budget.currency)}\n"
        f"{progress_bar}",
        reply_markup=get_main_keyboard(),
    )
