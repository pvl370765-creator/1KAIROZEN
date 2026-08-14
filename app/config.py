"""Application configuration and constants."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

class Settings:
    """Application settings class."""
    
    # Telegram Bot Token
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
    
    # xAI API Key & Settings
    XAI_API_KEY: str = os.getenv("XAI_API_KEY", "").strip()
    XAI_BASE_URL: str = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1").strip()
    XAI_MODEL: str = os.getenv("XAI_MODEL", "grok-4.6").strip()
    
    # Database Settings
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{BASE_DIR}/data/finance.db").strip()
    
    # Currency Settings
    DEFAULT_CURRENCY: str = os.getenv("DEFAULT_CURRENCY", "KZT").strip()
    
    # Currency symbols mapping
    CURRENCY_SYMBOLS: dict[str, str] = {
        "KZT": "₸",
        "USD": "$",
        "EUR": "€",
        "RUB": "₽",
    }
    
    # Default standard categories with their emojis
    DEFAULT_CATEGORIES: list[dict[str, str]] = [
        {"name": "Еда", "emoji": "🍔"},
        {"name": "Транспорт", "emoji": "🚕"},
        {"name": "Покупки", "emoji": "🛒"},
        {"name": "Развлечения", "emoji": "🎮"},
        {"name": "Учёба", "emoji": "📚"},
        {"name": "Дом", "emoji": "🏠"},
        {"name": "Здоровье", "emoji": "💊"},
        {"name": "Подписки", "emoji": "📱"},
        {"name": "Работа", "emoji": "💼"},
        {"name": "Путешествия", "emoji": "✈️"},
        {"name": "Подарки", "emoji": "🎁"},
        {"name": "Другое", "emoji": "📦"},
    ]

settings = Settings()
