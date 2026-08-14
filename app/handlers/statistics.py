"""Statistics, monthly reports, and CSV export handlers."""

import calendar
from datetime import date, datetime, timedelta
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.main import get_main_keyboard
from app.keyboards.statistics import get_statistics_keyboard
from app.services.statistics_service import StatisticsService
from app.utils.formatters import (
    format_amount,
    format_category_with_emoji,
    format_currency,
    format_date_ru,
    format_month_ru,
    generate_expenses_csv,
    render_progress_bar,
)

router = Router(name="statistics")


@router.message(Command("stats"))
@router.message(F.text == "📊 Статистика")
async def handle_statistics_menu(message: Message) -> None:
    """Show statistics overview and period picker."""
    telegram_id = message.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        month_summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    currency = month_summary["currency"]
    total = month_summary["total_amount"]
    month_title = format_month_ru(month_summary["month_str"])

    lines = [
        f"📊 **Статистика за {month_title}**\n",
        f"💰 Всего потрачено: **{format_currency(total, currency)}**",
        f"🧾 Количество расходов: **{month_summary['count']}**",
    ]

    if month_summary["top_category"]:
        top_name, top_val = month_summary["top_category"]
        top_formatted = format_category_with_emoji(top_name, month_summary["raw_categories"])
        lines.append(f"🏆 Топ-категория: {top_formatted} — **{format_currency(top_val, currency)}**")

    if month_summary["categories_breakdown"]:
        lines.append("\n**По категориям:**")
        for cat_name, cat_val in month_summary["categories_breakdown"][:6]:
            pct = (cat_val / total) * 100 if total > 0 else 0
            cat_str = format_category_with_emoji(cat_name, month_summary["raw_categories"])
            lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}** `({int(pct)}%)`")

    lines.append("\n_Выберите период для детального отчёта:_")

    await message.answer("\n".join(lines), reply_markup=get_statistics_keyboard())


@router.message(Command("today"))
@router.message(F.text == "📅 Сегодня")
async def handle_today_stats(message: Message) -> None:
    """Show detailed breakdown for today."""
    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        today_data = await stats_service.get_today_summary(telegram_id)

    currency = today_data["currency"]
    total = today_data["total_amount"]
    count = today_data["count"]
    today_str = format_date_ru(today_data["date"])

    if count == 0:
        await message.answer(
            f"📅 **Сегодня ({today_str})**\n\n"
            "У вас пока нет расходов за сегодня.\n\n"
            "Напишите, например: `2500 еда` чтобы добавить расход!",
            reply_markup=get_main_keyboard(),
        )
        return

    lines = [
        f"📅 **Сегодня ({today_str})**\n",
        f"💰 Потрачено: **{format_currency(total, currency)}**",
        f"🧾 Количество расходов: **{count}**\n",
        "**Категории:**",
    ]

    for cat_name, cat_val in today_data["categories"]:
        pct = (cat_val / total) * 100 if total > 0 else 0
        cat_str = format_category_with_emoji(cat_name, today_data["raw_categories"])
        lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}** `({int(pct)}%)`")

    await message.answer("\n".join(lines), reply_markup=get_main_keyboard())


@router.message(Command("month"))
@router.message(F.text == "📆 Этот месяц")
async def handle_this_month_stats(message: Message) -> None:
    """Show comprehensive monthly summary report."""
    telegram_id = message.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)
        summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)

    currency = summary["currency"]
    total = summary["total_amount"]
    month_name_upper = format_month_ru(summary["month_str"]).upper()

    if summary["count"] == 0:
        await message.answer(
            f"📊 **ИТОГИ: {month_name_upper}**\n\n"
            "В этом месяце пока нет расходов.\n"
            "Запишите первую трату, например: `1500 кофе`",
            reply_markup=get_main_keyboard(),
        )
        return

    lines = [
        f"📊 **ИТОГИ: {month_name_upper}**\n",
        f"💰 Всего потрачено: **{format_currency(total, currency)}**",
        f"📅 Дней с расходами: **{summary['days_with_expenses']}**",
        f"📈 Среднее в день: **{format_currency(summary['avg_per_day'], currency)}**",
    ]

    if summary["top_category"]:
        top_name, top_val = summary["top_category"]
        top_cat_str = format_category_with_emoji(top_name, summary["raw_categories"])
        lines.append(f"🏆 Самая дорогая категория: {top_cat_str} — **{format_currency(top_val, currency)}**")

    if summary["max_expense"] > 0:
        lines.append(f"💸 Самый большой расход: **{format_currency(summary['max_expense'], currency)}**")

    if summary["diff_percent"] is not None:
        sign = "+" if summary["diff_percent"] > 0 else ""
        icon = "📈" if summary["diff_percent"] > 0 else "📉"
        lines.append(f"{icon} По сравнению с прошлым месяцем: **{sign}{summary['diff_percent']:.1f}%**")

    if summary["categories_breakdown"]:
        lines.append("\n**📂 Расходы по категориям:**")
        for cat_name, cat_val in summary["categories_breakdown"]:
            pct = (cat_val / total) * 100 if total > 0 else 0
            cat_str = format_category_with_emoji(cat_name, summary["raw_categories"])
            lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}** `({pct:.1f}%)`")

    await message.answer("\n".join(lines), reply_markup=get_main_keyboard())


@router.callback_query(F.data.startswith("stats_period:"))
async def handle_stats_period_switch(callback: CallbackQuery) -> None:
    """Switch statistics views via inline buttons."""
    period = callback.data.split(":")[1]
    telegram_id = callback.from_user.id
    now = date.today()

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        stats_service = StatisticsService(repo)

        if period == "today":
            today_data = await stats_service.get_today_summary(telegram_id)
            total = today_data["total_amount"]
            currency = today_data["currency"]
            lines = [
                f"📅 **Сегодня ({format_date_ru(today_data['date'])})**\n",
                f"💰 Потрачено: **{format_currency(total, currency)}**",
                f"🧾 Расходов: **{today_data['count']}**\n",
            ]
            for cat_name, cat_val in today_data["categories"]:
                cat_str = format_category_with_emoji(cat_name, today_data["raw_categories"])
                lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}**")

            await callback.answer()
            await callback.message.edit_text("\n".join(lines), reply_markup=get_statistics_keyboard())

        elif period == "week":
            start_week = now - timedelta(days=7)
            summary = await stats_service.get_period_summary(telegram_id, start_week, now)
            total = summary["total_amount"]
            currency = summary["currency"]
            lines = [
                f"🗓️ **Статистика за 7 дней ({format_date_ru(start_week)} – {format_date_ru(now)})**\n",
                f"💰 Всего потрачено: **{format_currency(total, currency)}**",
                f"🧾 Расходов: **{summary['count']}**",
                f"📈 В среднем в день: **{format_currency(summary['avg_per_day'], currency)}**\n",
                "**Категории:**",
            ]
            for cat_name, cat_val in summary["categories_breakdown"]:
                cat_str = format_category_with_emoji(cat_name, summary["raw_categories"])
                lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}**")

            await callback.answer()
            await callback.message.edit_text("\n".join(lines), reply_markup=get_statistics_keyboard())

        elif period == "this_month":
            summary = await stats_service.get_month_summary(telegram_id, now.year, now.month)
            total = summary["total_amount"]
            currency = summary["currency"]
            lines = [
                f"📆 **Этот месяц ({format_month_ru(summary['month_str'])})**\n",
                f"💰 Всего: **{format_currency(total, currency)}**",
                f"🧾 Количество расходов: **{summary['count']}**",
                f"📈 Среднее в день: **{format_currency(summary['avg_per_day'], currency)}**\n",
                "**Категории:**",
            ]
            for cat_name, cat_val in summary["categories_breakdown"]:
                cat_str = format_category_with_emoji(cat_name, summary["raw_categories"])
                lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}**")

            await callback.answer()
            await callback.message.edit_text("\n".join(lines), reply_markup=get_statistics_keyboard())

        elif period == "last_month":
            prev_m = 12 if now.month == 1 else now.month - 1
            prev_y = now.year - 1 if now.month == 1 else now.year
            summary = await stats_service.get_month_summary(telegram_id, prev_y, prev_m)
            total = summary["total_amount"]
            currency = summary["currency"]
            lines = [
                f"📊 **Прошлый месяц ({format_month_ru(summary['month_str'])})**\n",
                f"💰 Всего потрачено: **{format_currency(total, currency)}**",
                f"🧾 Количество расходов: **{summary['count']}**\n",
                "**Категории:**",
            ]
            for cat_name, cat_val in summary["categories_breakdown"]:
                cat_str = format_category_with_emoji(cat_name, summary["raw_categories"])
                lines.append(f"• {cat_str}: **{format_currency(cat_val, currency)}**")

            await callback.answer()
            await callback.message.edit_text("\n".join(lines), reply_markup=get_statistics_keyboard())

        elif period == "compare":
            comparison = await stats_service.get_month_comparison(telegram_id, now.year, now.month)
            cur_str = format_month_ru(comparison["current_month_str"])
            prev_str = format_month_ru(comparison["previous_month_str"])
            currency = comparison["currency"]

            lines = [
                f"📈 **Сравнение месяцев ({cur_str} vs {prev_str})**\n",
                f"• {cur_str}: **{format_currency(comparison['current_total'], currency)}**",
                f"• {prev_str}: **{format_currency(comparison['previous_total'], currency)}**",
            ]

            if comparison["diff_percent"] is not None:
                sign = "+" if comparison["diff_percent"] > 0 else ""
                icon = "📈" if comparison["diff_percent"] > 0 else "📉"
                diff_formatted = format_currency(abs(comparison["diff_amount"]), currency)
                lines.append(f"\n{icon} Изменение: **{sign}{diff_formatted} ({sign}{comparison['diff_percent']:.1f}%)**")

            lines.append("\n**По категориям:**")
            for cat in comparison["categories"][:8]:
                c_str = format_category_with_emoji(cat["name"], comparison["raw_categories"])
                sign = "+" if cat["pct_change"] > 0 else ""
                lines.append(f"• {c_str}: **{sign}{cat['pct_change']:.1f}%** ({format_currency(cat['current'], currency)})")

            await callback.answer()
            await callback.message.edit_text("\n".join(lines), reply_markup=get_statistics_keyboard())


@router.callback_query(F.data == "stats_action:export_csv")
async def handle_export_csv_callback(callback: CallbackQuery) -> None:
    """Generate and send CSV export file."""
    telegram_id = callback.from_user.id
    await callback.answer("⏳ Формируем CSV-файл...")

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)
        expenses = await repo.get_all_user_expenses(telegram_id)

    if not expenses:
        await callback.message.answer("У вас пока нет расходов для экспорта.")
        return

    csv_bytes = generate_expenses_csv(expenses, user.currency)
    doc = BufferedInputFile(csv_bytes, filename=f"finance_ai_expenses_{date.today().strftime('%Y%m%d')}.csv")

    await callback.message.answer_document(
        document=doc,
        caption=f"📤 **Экспорт расходов Finance AI**\n\nВсего записей: {len(expenses)}\nВалюта: {user.currency}",
    )
