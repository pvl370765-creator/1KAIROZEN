"""Start handler and main greeting."""

from datetime import date
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.main import get_main_keyboard, get_start_keyboard
from app.services.budget_service import BudgetService
from app.services.statistics_service import StatisticsService
from app.states.expense_states import ExpenseStates
from app.utils.formatters import format_currency

router = Router(name="start")


@router.message(CommandStart())
async def handle_start(message: Message, state: FSMContext) -> None:
    """Handle /start command with rich welcome overview."""
    await state.clear()

    telegram_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id, username, first_name)
        stats_service = StatisticsService(repo)
        budget_service = BudgetService(repo)

        today_stats = await stats_service.get_today_summary(telegram_id)
        now = date.today()
        month_str = now.strftime("%Y-%m")
        budget_info = await budget_service.get_budget_status(telegram_id, month_str)

        # Check if user has any expenses recorded yet
        recent = await repo.get_recent_expenses(telegram_id, limit=1)

    if not recent:
        # First-time greeting
        welcome_text = (
            "👋 **Привет!**\n\n"
            "Я **Finance AI** — твой умный помощник для контроля расходов прямо в Telegram.\n\n"
            "Тебе больше не нужно заполнять сложные формы или помнить команды. Просто пиши обычным текстом:\n\n"
            "• `2500 еда`\n"
            "• `купил кофе за 1200`\n"
            "• `такси 1800`\n"
            "• `вчера потратил 3000 на кино`\n\n"
            "Я сохраню расход, посчитаю статистику и помогу разобраться, куда уходят деньги.\n\n"
            "Начнём?"
        )
        await message.answer(
            welcome_text,
            reply_markup=get_main_keyboard(),
        )
        await message.answer(
            "Нажми кнопку ниже или сразу отправь сумму с описанием:",
            reply_markup=get_start_keyboard(),
        )
    else:
        # Returning user dashboard
        dash_lines = [
            "💰 **Finance AI**\n",
            "Твой финансовый помощник готов к работе.\n",
            f"📅 **Сегодня:** {format_currency(today_stats['total_amount'], user.currency)}",
        ]

        if budget_info["has_budget"]:
            dash_lines.append(f"📆 **Этот месяц:** {format_currency(budget_info['spent_amount'], user.currency)}")
            dash_lines.append(f"🎯 **Бюджет:** {format_currency(budget_info['budget_amount'], user.currency)}")
            dash_lines.append(f"⏳ **Осталось:** {format_currency(budget_info['remaining'], user.currency)}")
        else:
            month_stats = await stats_service.get_month_summary(telegram_id, now.year, now.month)
            dash_lines.append(f"📆 **Этот месяц:** {format_currency(month_stats['total_amount'], user.currency)}")

        dash_lines.append("\n_Отправь сообщение с расходом (например: «кофе 1200») или выбери действие:_")

        await message.answer(
            "\n".join(dash_lines),
            reply_markup=get_main_keyboard(),
        )


@router.callback_query(F.data == "cmd_add_expense")
async def handle_start_add_callback(callback: CallbackQuery, state: FSMContext) -> None:
    """Trigger expense input prompt from start button."""
    await callback.answer()
    await state.set_state(ExpenseStates.waiting_for_expense_text)
    await callback.message.answer(
        "✍️ **Напиши сумму и описание расхода.**\n\n"
        "Например:\n"
        "• `2500 еда`\n"
        "• `такси 1800`\n"
        "• `купил кроссовки 25000`",
    )
