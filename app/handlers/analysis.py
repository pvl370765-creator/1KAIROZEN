"""AI Analysis and financial reasoning handlers."""

import re
from datetime import date
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.main import get_main_keyboard
from app.services.ai_service import AIService
from app.services.statistics_service import StatisticsService
from app.utils.formatters import format_category_with_emoji, format_currency, format_month_ru

router = Router(name="analysis")


@router.message(Command("analysis"))
@router.message(F.text == "💡 AI-анализ")
@router.callback_query(F.data == "stats_action:ai_analysis")
async def handle_ai_analysis(event: Message | CallbackQuery) -> None:
    """Perform smart AI analysis on current month financial metrics using Grok 4.6."""
    telegram_id = event.from_user.id
    now = date.today()

    if isinstance(event, CallbackQuery):
        await event.answer("🧠 Анализируем ваши финансы...")
        target_msg = event.message
    else:
        target_msg = await event.answer("🧠 **Finance AI анализирует ваши расходы...**")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)
        comparison = await stats_service.get_month_comparison(telegram_id, now.year, now.month)

    if summary["count"] == 0:
        await target_msg.edit_text(
            "💡 **AI-анализ расходов**\n\n"
            "В этом месяце пока нет записей о расходах.\n"
            "Добавьте хотя бы несколько трат, чтобы Grok 4.6 смог составить персонализированный отчёт и рекомендации.",
            reply_markup=get_main_keyboard(),
        )
        return

    # Prepare privacy-safe aggregated payload
    payload = {
        "period": format_month_ru(summary["month_str"]),
        "total_spent": summary["total_amount"],
        "currency": user.currency,
        "expense_count": summary["count"],
        "avg_daily_spent": round(summary["avg_per_day"], 2),
        "days_with_expenses": summary["days_with_expenses"],
        "max_single_expense": summary["max_expense"],
        "budget": summary.get("budget"),
        "top_category": summary.get("top_category"),
        "categories_breakdown": summary.get("categories_breakdown", []),
        "previous_month_total": summary.get("prev_month_total"),
        "month_over_month_diff_percent": summary.get("diff_percent"),
        "category_shifts": [
            {"category": c["name"], "spent": c["current"], "change_pct": round(c["pct_change"], 1)}
            for c in comparison.get("categories", [])[:6]
        ],
    }

    ai_service = AIService()
    analysis_text = await ai_service.analyze_finances(payload, user.currency)

    if isinstance(event, CallbackQuery):
        await event.message.answer(analysis_text or "⚠️ Не удалось сформировать анализ.", reply_markup=get_main_keyboard())
    else:
        await target_msg.edit_text(analysis_text or "⚠️ Не удалось сформировать анализ.", reply_markup=get_main_keyboard())


# Direct deterministic answers to natural questions (without AI invocation when SQLite suffices)
@router.message(F.text.regexp(r"(?i)^сколько я потратил(?:а)?(?:\s+в\s+этом\s+месяце|\s+за\s+месяц)?\??$"))
async def handle_how_much_spent_month(message: Message) -> None:
    """Answer 'Сколько я потратил в этом месяце?' directly from SQLite."""
    telegram_id = message.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    currency = summary["currency"]
    total = summary["total_amount"]
    month_name = format_month_ru(summary["month_str"])

    await message.answer(
        f"💰 В **{month_name}** вы потратили **{format_currency(total, currency)}** "
        f"({summary['count']} операций).",
        reply_markup=get_main_keyboard(),
    )


@router.message(F.text.regexp(r"(?i)^сколько я потратил(?:а)?\s+на\s+(.+)\??$"))
async def handle_how_much_spent_category(message: Message) -> None:
    """Answer 'Сколько я потратил на еду?' directly from SQLite."""
    match = re.search(r"(?i)^сколько я потратил(?:а)?\s+на\s+(.+)\??$", message.text or "")
    if not match:
        return

    cat_query = match.group(1).strip().lower()
    telegram_id = message.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    # Search category
    matched_amount = 0.0
    matched_name = cat_query
    for cat_name, cat_val in summary["categories_breakdown"]:
        if cat_query in cat_name.lower() or cat_name.lower() in cat_query:
            matched_amount = cat_val
            matched_name = cat_name
            break

    curr = summary["currency"]
    month_name = format_month_ru(summary["month_str"])
    cat_str = format_category_with_emoji(matched_name, summary["raw_categories"])

    await message.answer(
        f"В {month_name} на {cat_str} потрачено: **{format_currency(matched_amount, curr)}**.",
        reply_markup=get_main_keyboard(),
    )


@router.message(F.text.regexp(r"(?i)^на что я больше всего трачу\??$"))
async def handle_top_expense_category(message: Message) -> None:
    """Answer 'На что я больше всего трачу?' directly from SQLite."""
    telegram_id = message.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    if not summary["top_category"]:
        await message.answer("У вас пока нет расходов в этом месяце.")
        return

    top_name, top_val = summary["top_category"]
    total = summary["total_amount"]
    pct = (top_val / total) * 100 if total > 0 else 0
    cat_str = format_category_with_emoji(top_name, summary["raw_categories"])
    curr = summary["currency"]

    await message.answer(
        f"🏆 Ваша самая большая статья расходов в этом месяце — {cat_str}: **{format_currency(top_val, curr)}** ({pct:.1f}% всех трат).",
        reply_markup=get_main_keyboard(),
    )


# Contextual reasoning questions handled via Grok 4.6
@router.message(F.text.regexp(r"(?i)^(?:почему я так много потратил|как мне тратить меньше|как сэкономить)\??.*$"))
async def handle_complex_finance_question(message: Message) -> None:
    """Handle advisory questions with SQLite context + Grok 4.6."""
    telegram_id = message.from_user.id
    now = date.today()
    wait_msg = await message.answer("🤔 **Finance AI готовит персональный ответ...**")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    context_data = {
        "month": format_month_ru(summary["month_str"]),
        "total_spent": summary["total_amount"],
        "currency": user.currency,
        "budget": summary.get("budget"),
        "top_categories": summary.get("categories_breakdown", [])[:5],
        "max_single_expense": summary.get("max_expense"),
        "avg_daily_spent": summary.get("avg_per_day"),
    }

    ai_service = AIService()
    answer = await ai_service.answer_finance_question(
        question=message.text or "",
        context_data=context_data,
        user_currency=user.currency,
    )

    await wait_msg.edit_text(
        answer or "⚠️ Не удалось сформировать ответ. Попробуйте уточнить вопрос.",
        reply_markup=get_main_keyboard(),
    )
