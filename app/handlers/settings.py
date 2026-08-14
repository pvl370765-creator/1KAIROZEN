"""Settings and profile management handlers."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from app.database.engine import async_session_factory
from app.database.repository import FinanceRepository
from app.keyboards.goals import (
    get_currency_keyboard,
    get_settings_keyboard,
    get_wipe_confirm_keyboard,
)
from app.keyboards.main import get_cancel_keyboard, get_main_keyboard
from app.states.expense_states import CategoryStates, SettingsStates
from app.utils.validators import validate_category_name

router = Router(name="settings")


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Настройки")
async def handle_settings_menu(message: Message) -> None:
    """Open settings menu."""
    telegram_id = message.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)

    text = (
        "⚙️ **Настройки Finance AI**\n\n"
        f"• **Текущая валюта:** {user.currency}\n"
        f"• **Уведомления:** {'Включены 🔔' if user.notifications_enabled else 'Выключены 🔕'}\n\n"
        "_Выберите параметр для изменения:_"
    )

    await message.answer(
        text,
        reply_markup=get_settings_keyboard(user.currency, user.notifications_enabled),
    )


@router.callback_query(F.data == "settings_back")
async def handle_settings_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Return to main settings menu."""
    await state.clear()
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)

    await callback.answer()
    text = (
        "⚙️ **Настройки Finance AI**\n\n"
        f"• **Текущая валюта:** {user.currency}\n"
        f"• **Уведомления:** {'Включены 🔔' if user.notifications_enabled else 'Выключены 🔕'}\n\n"
        "_Выберите параметр для изменения:_"
    )
    await callback.message.edit_text(
        text,
        reply_markup=get_settings_keyboard(user.currency, user.notifications_enabled),
    )


@router.callback_query(F.data == "settings_change_currency")
async def handle_change_currency_prompt(callback: CallbackQuery) -> None:
    """Show currency choices."""
    await callback.answer()
    await callback.message.edit_text(
        "💱 **Выберите основную валюту для отображения и расчётов:**",
        reply_markup=get_currency_keyboard(),
    )


@router.callback_query(F.data.startswith("set_curr:"))
async def handle_set_currency(callback: CallbackQuery) -> None:
    """Save selected currency."""
    currency_code = callback.data.split(":")[1]
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        await repo.update_user_currency(telegram_id, currency_code)
        user = await repo.get_or_create_user(telegram_id)

    await callback.answer(f"Валюта изменена на {currency_code}")
    text = (
        f"✅ **Валюта успешно изменена на {currency_code}!**\n\n"
        f"• **Текущая валюта:** {user.currency}\n"
        f"• **Уведомления:** {'Включены 🔔' if user.notifications_enabled else 'Выключены 🔕'}\n\n"
        "_Выберите параметр для изменения:_"
    )
    await callback.message.edit_text(
        text,
        reply_markup=get_settings_keyboard(user.currency, user.notifications_enabled),
    )


@router.callback_query(F.data == "settings_toggle_notif")
async def handle_toggle_notifications(callback: CallbackQuery) -> None:
    """Toggle notifications on or off."""
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        user = await repo.get_or_create_user(telegram_id)
        new_status = not user.notifications_enabled
        await repo.toggle_user_notifications(telegram_id, new_status)
        user.notifications_enabled = new_status

    status_str = "включены 🔔" if new_status else "выключены 🔕"
    await callback.answer(f"Уведомления {status_str}")

    text = (
        f"🔔 **Уведомления {status_str}!**\n\n"
        f"• **Текущая валюта:** {user.currency}\n"
        f"• **Уведомления:** {'Включены 🔔' if user.notifications_enabled else 'Выключены 🔕'}\n\n"
        "_Выберите параметр для изменения:_"
    )
    await callback.message.edit_text(
        text,
        reply_markup=get_settings_keyboard(user.currency, user.notifications_enabled),
    )


@router.callback_query(F.data == "settings_add_category")
async def handle_add_category_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    """Start custom category creation."""
    await callback.answer()
    await state.set_state(CategoryStates.waiting_for_category_name)
    await callback.message.answer(
        "📂 **Создание собственной категории**\n\n"
        "Шаг 1 из 2: Введите название категории (например: *Хобби*, *Автомобиль*, *Питомцы*):",
        reply_markup=get_cancel_keyboard(),
    )


@router.message(CategoryStates.waiting_for_category_name)
async def handle_category_name_save(message: Message, state: FSMContext) -> None:
    """Step 1: Category name received."""
    raw_name = message.text or ""
    is_valid, err = validate_category_name(raw_name)
    if not is_valid:
        await message.answer(f"⚠️ {err} Попробуйте ещё раз:")
        return

    await state.update_data(new_cat_name=raw_name.strip())
    await state.set_state(CategoryStates.waiting_for_category_emoji)
    await message.answer(
        "Шаг 2 из 2: Отправьте эмодзи для этой категории (например: 🎨, 🚗, 🐶 или напишите *Пропустить*):"
    )


@router.message(CategoryStates.waiting_for_category_emoji)
async def handle_category_emoji_save(message: Message, state: FSMContext) -> None:
    """Step 2: Category emoji received and saved."""
    data = await state.get_data()
    name = data.get("new_cat_name", "Категория")
    await state.clear()

    raw_emoji = (message.text or "").strip()
    emoji = "📦" if raw_emoji.lower() in ["пропустить", "нет", "-", "skip"] or not raw_emoji else raw_emoji[:2]

    telegram_id = message.from_user.id
    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        created = await repo.add_custom_category(telegram_id, name, emoji)

    if created:
        await message.answer(
            f"✅ **Категория создана:** {created.emoji} {created.name}\n\n"
            "Теперь бот будет учитывать её при распознавании ваших расходов!",
            reply_markup=get_main_keyboard(),
        )
    else:
        await message.answer(
            f"⚠️ Категория «{name}» уже существует.",
            reply_markup=get_main_keyboard(),
        )


@router.callback_query(F.data == "settings_wipe_ask")
async def handle_wipe_ask(callback: CallbackQuery) -> None:
    """Prompt user with warning before deleting all data."""
    await callback.answer()
    text = (
        "⚠️ **ВНИМАНИЕ! УДАЛЕНИЕ ВСЕХ ДАННЫХ**\n\n"
        "Это действие **безвозвратно удалит**:\n"
        "• Все ваши сохранённые расходы\n"
        "• Историю и статистику\n"
        "• Установленные бюджеты\n"
        "• Все финансовые цели и накопления\n"
        "• Пользовательские категории\n\n"
        "Отменить это действие будет невозможно.\n"
        "Вы уверены, что хотите продолжить?"
    )
    await callback.message.edit_text(text, reply_markup=get_wipe_confirm_keyboard())


@router.callback_query(F.data == "settings_wipe_confirm")
async def handle_wipe_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    """Execute complete data deletion."""
    await state.clear()
    telegram_id = callback.from_user.id

    async with async_session_factory() as session:
        repo = FinanceRepository(session)
        deleted = await repo.delete_all_user_data(telegram_id)

    if deleted:
        await callback.answer("Все данные удалены.")
        await callback.message.edit_text(
            "🗑️ **Все ваши данные были успешно и безвозвратно удалены.**\n\n"
            "Если захотите начать заново, просто отправьте команду /start."
        )
    else:
        await callback.answer("Ошибка при удалении данных.", show_alert=True)
