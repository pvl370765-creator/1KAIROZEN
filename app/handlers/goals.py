"""Financial goals handlers."""

import re
from typing import Optional
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.goals import (
    get_goal_actions_keyboard,
    get_goal_delete_confirm_keyboard,
    get_goals_list_keyboard,
)
from app.keyboards.main import get_cancel_keyboard, get_main_keyboard
from app.services.goal_service import GoalService
from app.states.expense_states import GoalStates
from app.utils.formatters import format_currency, render_progress_bar
from app.utils.validators import validate_amount

router = Router(name="goals")


@router.message(Command("goals"))
@router.message(F.text == "🏆 Цели")
async def handle_goals_menu(message: Message) -> None:
    """Show list of active financial goals."""
    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goals = await goal_service.get_all_goals(telegram_id)

    if not goals:
        text = (
            "🏆 **Финансовые цели**\n\n"
            "У вас пока нет активных целей накопления.\n\n"
            "Вы можете создать цель одной фразой, например:\n"
            "• `Хочу накопить 300000 на новый телефон`\n"
            "• `Накопить 1000000 на отпуск`\n\n"
            "_Или нажмите кнопку ниже для создания цели._"
        )
    else:
        lines = ["🏆 **Ваши финансовые цели:**\n"]
        for g in goals:
            bar = render_progress_bar(g.current_amount, g.target_amount, length=8)
            curr = format_currency(g.current_amount, g.currency)
            targ = format_currency(g.target_amount, g.currency)
            pct = int((g.current_amount / g.target_amount) * 100) if g.target_amount > 0 else 0
            icon = "🎉" if g.current_amount >= g.target_amount else "🎯"
            lines.append(f"{icon} **{g.name}**\n{curr} / {targ}\n{bar}\n")
        lines.append("_Нажмите на цель для пополнения или управления:_")
        text = "\n".join(lines)

    await message.answer(text, reply_markup=get_goals_list_keyboard(goals))


@router.callback_query(F.data == "goal_list_back")
async def handle_goal_back_list(callback: CallbackQuery) -> None:
    """Return to goals list view."""
    telegram_id = callback.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goals = await goal_service.get_all_goals(telegram_id)

    await callback.answer()
    lines = ["🏆 **Ваши финансовые цели:**\n"]
    for g in goals:
        bar = render_progress_bar(g.current_amount, g.target_amount, length=8)
        curr = format_currency(g.current_amount, g.currency)
        targ = format_currency(g.target_amount, g.currency)
        icon = "🎉" if g.current_amount >= g.target_amount else "🎯"
        lines.append(f"{icon} **{g.name}**\n{curr} / {targ}\n{bar}\n")

    await callback.message.edit_text("\n".join(lines), reply_markup=get_goals_list_keyboard(goals))


@router.callback_query(F.data.startswith("goal_view:"))
async def handle_goal_view(callback: CallbackQuery) -> None:
    """View details of a specific goal."""
    goal_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goal = await goal_service.get_goal(telegram_id, goal_id)

    if not goal:
        await callback.answer("Цель не найдена.", show_alert=True)
        return

    await callback.answer()
    card = goal_service.format_goal_card(goal)
    await callback.message.edit_text(card, reply_markup=get_goal_actions_keyboard(goal.id))


@router.callback_query(F.data.startswith("goal_topup:"))
async def handle_goal_topup_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt user for amount to deposit to goal."""
    goal_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goal = await goal_service.get_goal(telegram_id, goal_id)

    if not goal:
        await callback.answer("Цель не найдена.", show_alert=True)
        return

    await callback.answer()
    await state.update_data(target_goal_id=goal_id)
    await state.set_state(GoalStates.waiting_for_goal_topup)

    await callback.message.answer(
        f"💵 **Пополнение цели: «{goal.name}»**\n\n"
        f"Текущий прогресс: {format_currency(goal.current_amount, goal.currency)} из {format_currency(goal.target_amount, goal.currency)}\n\n"
        "Введите сумму, которую хотите добавить к цели:",
        reply_markup=get_cancel_keyboard(),
    )


@router.message(GoalStates.waiting_for_goal_topup)
async def handle_goal_topup_save(message: Message, state: FSMContext) -> None:
    """Save deposit to goal."""
    data = await state.get_data()
    goal_id = data.get("target_goal_id")
    await state.clear()

    is_valid, amount, err = validate_amount(message.text or "")
    if not is_valid or amount is None:
        await message.answer(f"⚠️ {err or 'Некорректная сумма.'}", reply_markup=get_main_keyboard())
        return

    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        updated_goal = await goal_service.top_up_goal(telegram_id, goal_id, amount)

    if not updated_goal:
        await message.answer("⚠️ Не удалось пополнить цель.", reply_markup=get_main_keyboard())
        return

    card = goal_service.format_goal_card(updated_goal)
    await message.answer(
        f"✅ **Цель пополнена на +{format_currency(amount, updated_goal.currency)}!**\n\n{card}",
        reply_markup=get_main_keyboard(),
    )


@router.callback_query(F.data == "goal_create_new")
async def handle_goal_create_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    """Interactive goal creation flow."""
    await callback.answer()
    await state.set_state(GoalStates.waiting_for_goal_name)
    await callback.message.answer(
        "🎯 **Создание новой цели**\n\n"
        "Шаг 1 из 3: Введите название цели (например: *Новый ноутбук*, *Отпуск на море*):",
        reply_markup=get_cancel_keyboard(),
    )


@router.message(GoalStates.waiting_for_goal_name)
async def handle_goal_name_input(message: Message, state: FSMContext) -> None:
    """Step 1: Goal name received."""
    name = (message.text or "").strip()
    if not name or len(name) > 100:
        await message.answer("⚠️ Название должно быть от 1 до 100 символов. Попробуйте ещё раз:")
        return

    await state.update_data(new_goal_name=name)
    await state.set_state(GoalStates.waiting_for_goal_target)
    await message.answer("Шаг 2 из 3: Введите целевую сумму (например: `350000`):")


@router.message(GoalStates.waiting_for_goal_target)
async def handle_goal_target_input(message: Message, state: FSMContext) -> None:
    """Step 2: Target amount received."""
    is_valid, amount, err = validate_amount(message.text or "")
    if not is_valid or amount is None:
        await message.answer(f"⚠️ {err or 'Некорректная сумма.'} Введите число:")
        return

    await state.update_data(new_goal_target=amount)
    await state.set_state(GoalStates.waiting_for_goal_deadline)
    await message.answer(
        "Шаг 3 из 3: Укажите желаемый срок/дедлайн (например: *31 декабря 2026* или напишите *Пропустить*):"
    )


@router.message(GoalStates.waiting_for_goal_deadline)
async def handle_goal_deadline_input(message: Message, state: FSMContext) -> None:
    """Step 3: Deadline received and goal created."""
    data = await state.get_data()
    name = data.get("new_goal_name", "Цель")
    target = float(data.get("new_goal_target", 0.0))
    await state.clear()

    raw_deadline = (message.text or "").strip()
    deadline = None if raw_deadline.lower() in ["пропустить", "нет", "-", "skip"] else raw_deadline

    telegram_id = message.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goal = await goal_service.create_goal(
            telegram_id=telegram_id,
            name=name,
            target_amount=target,
            deadline=deadline,
        )
        card = goal_service.format_goal_card(goal)

    await message.answer(
        f"🎯 **Цель успешно создана!**\n\n{card}",
        reply_markup=get_main_keyboard(),
    )


@router.callback_query(F.data.startswith("goal_del_ask:"))
async def handle_goal_delete_ask(callback: CallbackQuery) -> None:
    """Ask confirmation to delete goal."""
    goal_id = int(callback.data.split(":")[1])
    await callback.answer()
    await callback.message.edit_text(
        "❓ **Вы действительно хотите удалить эту цель?**",
        reply_markup=get_goal_delete_confirm_keyboard(goal_id),
    )


@router.callback_query(F.data.startswith("goal_del_confirm:"))
async def handle_goal_delete_confirm(callback: CallbackQuery) -> None:
    """Execute goal deletion."""
    goal_id = int(callback.data.split(":")[1])
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        deleted = await goal_service.delete_goal(telegram_id, goal_id)

    if deleted:
        await callback.answer("Цель удалена.")
        await callback.message.edit_text("🗑️ **Цель успешно удалена.**")
    else:
        await callback.answer("Ошибка при удалении цели.", show_alert=True)


# Natural language pattern for goal creation: "Хочу накопить 300000 на новый телефон"
@router.message(F.text.regexp(r"(?i)(?:хочу\s+)?накопить\s+(\d+(?:[\s.,]\d+)?)\s+(?:на\s+)?(.+)"))
async def handle_nl_goal_create(message: Message) -> None:
    """Catch natural language goal creation."""
    match = re.search(r"(?i)(?:хочу\s+)?накопить\s+(\d+(?:[\s.,]\d+)?)\s+(?:на\s+)?(.+)", message.text or "")
    if not match:
        return

    amount_str = match.group(1)
    name_str = match.group(2).strip()

    is_valid, target, _ = validate_amount(amount_str)
    if not is_valid or target is None:
        return

    telegram_id = message.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goal = await goal_service.create_goal(
            telegram_id=telegram_id,
            name=name_str.capitalize(),
            target_amount=target,
        )
        card = goal_service.format_goal_card(goal)

    await message.answer(
        f"🎯 **Цель создана:**\n\n{card}",
        reply_markup=get_main_keyboard(),
    )


# Natural language pattern for goal topup: "добавил 20000 на телефон"
@router.message(F.text.regexp(r"(?i)(?:добавил|внёс|внес|пополнил|отложил)\s+(\d+(?:[\s.,]\d+)?)\s+(?:на\s+)?(.+)"))
async def handle_nl_goal_topup(message: Message) -> None:
    """Catch natural language goal topup."""
    match = re.search(r"(?i)(?:добавил|внёс|внес|пополнил|отложил)\s+(\d+(?:[\s.,]\d+)?)\s+(?:на\s+)?(.+)", message.text or "")
    if not match:
        return

    amount_str = match.group(1)
    keyword = match.group(2).strip().lower()

    is_valid, amount, _ = validate_amount(amount_str)
    if not is_valid or amount is None:
        return

    telegram_id = message.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        goal_service = GoalService(repo)
        goals = await goal_service.get_all_goals(telegram_id)

        # Match goal by name
        matched_goal = None
        for g in goals:
            if keyword in g.name.lower() or g.name.lower() in keyword:
                matched_goal = g
                break

        if not matched_goal:
            return  # Let normal expense handler catch if it wasn't a goal

        updated = await goal_service.top_up_goal(telegram_id, matched_goal.id, amount)
        if updated:
            card = goal_service.format_goal_card(updated)
            await message.answer(
                f"✅ **Внесено +{format_currency(amount, updated.currency)} в цель «{updated.name}»!**\n\n{card}",
                reply_markup=get_main_keyboard(),
            )
