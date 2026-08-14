"""Handlers package."""

from aiogram import Dispatcher
from app.handlers.analysis import router as analysis_router
from app.handlers.budget import router as budget_router
from app.handlers.expenses import router as expenses_router
from app.handlers.goals import router as goals_router
from app.handlers.help import router as help_router
from app.handlers.settings import router as settings_router
from app.handlers.start import router as start_router
from app.handlers.statistics import router as statistics_router


def register_all_handlers(dp: Dispatcher) -> None:
    """Register all routers in dispatcher in orderly priority."""
    dp.include_router(start_router)
    dp.include_router(help_router)
    dp.include_router(settings_router)
    dp.include_router(statistics_router)
    dp.include_router(budget_router)
    dp.include_router(goals_router)
    dp.include_router(analysis_router)
    # Expenses router catches general text messages, keep it last
    dp.include_router(expenses_router)
