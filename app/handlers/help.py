"""Help and cancellation handlers."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.keyboards.main import get_main_keyboard

router = Router(name="help")


@router.message(Command("help"))
async def handle_help(message: Message) -> None:
    """Show comprehensive help and tips."""
    help_text = (
        "📖 **Справка по Finance AI**\n\n"
        "**Как добавлять расходы?**\n"
        "Просто напиши в чат естественным языком:\n"
        "• `кофе 1200` — добавит расход 1 200 ₸ в категорию «Еда»\n"
        "• `такси 1800` — добавит в категорию «Транспорт»\n"
        "• `вчера 3500 продукты` — запишет расход вчерашней датой\n"
        "• `5000` — бот предложит выбрать категорию кнопками\n\n"
        "**Финансовые цели:**\n"
        "• «Хочу накопить 300000 на новый телефон» — создаст цель\n"
        "• «добавил 20000 на телефон» — пополнит цель\n\n"
        "**Команды бота:**\n"
        "/start — Главное меню\n"
        "/add — Добавить расход\n"
        "/today — Расходы за сегодня\n"
        "/month — Итоги текущего месяца\n"
        "/stats — Меню статистики и графиков\n"
        "/budget — Управление бюджетом\n"
        "/goals — Список финансовых целей\n"
        "/analysis — Интеллектуальный AI-анализ трат\n"
        "/settings — Настройки валюты и уведомлений\n"
        "/cancel — Отменить текущее действие"
    )
    await message.answer(help_text, reply_markup=get_main_keyboard())


@router.message(Command("cancel"))
@router.message(F.text.in_(["❌ Отмена", "Отмена", "/cancel"]))
async def handle_cancel(message: Message, state: FSMContext) -> None:
    """Cancel current FSM operation."""
    current_state = await state.get_state()
    await state.clear()
    if current_state is not None:
        await message.answer("❌ Действие отменено.", reply_markup=get_main_keyboard())
    else:
        await message.answer("Главное меню:", reply_markup=get_main_keyboard())


@router.callback_query(F.data == "cancel_action")
async def handle_cancel_callback(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel inline action."""
    await state.clear()
    await callback.answer("Действие отменено.")
    try:
        await callback.message.delete()
    except Exception:
        await callback.message.edit_text("❌ Действие отменено.")
