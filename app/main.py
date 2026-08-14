"""Main entry point for Finance AI Telegram Bot."""

import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeDefault, ErrorEvent
from app.config import settings
from app.database.engine import init_db
from app.handlers import register_all_handlers

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("finance_ai")


async def setup_bot_commands(bot: Bot) -> None:
    """Register bot commands list in Telegram menu button."""
    commands = [
        BotCommand(command="start", description="🏠 Главное меню и баланс"),
        BotCommand(command="add", description="💰 Добавить расход"),
        BotCommand(command="today", description="📅 Расходы за сегодня"),
        BotCommand(command="month", description="📆 Итоги этого месяца"),
        BotCommand(command="stats", description="📊 Детальная статистика"),
        BotCommand(command="budget", description="🎯 Месячный бюджет"),
        BotCommand(command="goals", description="🏆 Финансовые цели"),
        BotCommand(command="analysis", description="💡 AI-анализ трат (Grok 4.6)"),
        BotCommand(command="settings", description="⚙️ Настройки и валюта"),
        BotCommand(command="help", description="📖 Справка и примеры"),
        BotCommand(command="cancel", description="❌ Отмена действия"),
    ]
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeDefault())
        logger.info("Bot commands menu registered successfully.")
    except Exception as e:
        logger.warning(f"Could not register bot commands menu: {e}")


async def global_error_handler(event: ErrorEvent) -> bool:
    """Global unhandled exception catcher."""
    logger.error(
        f"Unhandled exception while processing update {event.update}: {event.exception}",
        exc_info=event.exception,
    )
    # Notify user gracefully if update has a message or callback
    try:
        if event.update.message:
            await event.update.message.answer("⚠️ **Не удалось обработать запрос. Попробуйте ещё раз.**")
        elif event.update.callback_query:
            await event.update.callback_query.answer("⚠️ Произошла ошибка. Попробуйте снова.", show_alert=True)
    except Exception as err:
        logger.error(f"Failed to send error notification to user: {err}")
    return True


async def main() -> None:
    """Initialize resources and launch long-polling."""
    logger.info("Starting Finance AI Bot initialization...")

    if not settings.BOT_TOKEN:
        logger.critical(
            "CRITICAL: BOT_TOKEN is empty! Please configure BOT_TOKEN in your .env file."
        )
        print("\n" + "=" * 60)
        print("❌ ОШИБКА: BOT_TOKEN не указан в файле .env!")
        print("Пожалуйста, скопируйте .env.example в .env и укажите ваш токен:")
        print("BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ")
        print("=" * 60 + "\n")
        return

    # 1. Initialize database tables
    logger.info("Connecting to database and creating tables...")
    await init_db()

    # 2. Instantiate Bot with Markdown parse mode
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN),
    )

    # 3. Create Dispatcher with FSM in-memory storage
    dp = Dispatcher(storage=MemoryStorage())

    # 4. Register error handler
    dp.errors.register(global_error_handler)

    # 5. Register all feature routers
    register_all_handlers(dp)

    # 6. Set up Telegram commands menu
    await setup_bot_commands(bot)

    # 7. Start polling
    logger.info("Finance AI Bot is running and listening for Telegram updates...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot process terminated.")
