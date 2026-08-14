"""AI Service connecting to xAI API (Grok 4.6) using the OpenAI Python SDK."""

import json
import logging
from datetime import date
from typing import Any, Optional
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)


class AIService:
    """Service for AI operations using xAI Grok 4.6 model."""

    def __init__(self) -> None:
        self.api_key = settings.XAI_API_KEY
        self.base_url = settings.XAI_BASE_URL
        self.model = settings.XAI_MODEL
        self._client: Optional[AsyncOpenAI] = None

    @property
    def client(self) -> Optional[AsyncOpenAI]:
        """Lazy-initialize AsyncOpenAI client."""
        if not self.api_key:
            return None
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
        return self._client

    async def parse_expense(
        self,
        text: str,
        user_currency: str = "KZT",
        categories: Optional[list[str]] = None,
        reference_date: Optional[date] = None,
    ) -> Optional[dict[str, Any]]:
        """
        Parse natural language expense message into structured JSON.
        Uses Grok 4.6 with strict schema output.
        """
        if not self.client:
            logger.warning("xAI API key is missing. Skipping AI parsing.")
            return None

        today_str = (reference_date or date.today()).strftime("%Y-%m-%d")
        cats_list = ", ".join(categories) if categories else "Еда, Транспорт, Покупки, Развлечения, Учёба, Дом, Здоровье, Подписки, Работа, Другое"

        system_prompt = f"""Ты — интеллектуальный финансовый парсер для Telegram-бота.
Твоя задача — извлечь данные о расходе из сообщения пользователя на русском (или казахском/английском) языке.

Сегодняшняя дата: {today_str}
Основная валюта пользователя: {user_currency}
Доступные категории: {cats_list}

Правила:
1. Если пользователь упомянул относительную дату (например, "вчера", "позавчера", "в прошлую пятницу"), вычисли точную дату YYYY-MM-DD относительно сегодняшней даты {today_str}.
2. Извлеки числовую сумму (целое или десятичное число).
3. Сопоставь расход с наиболее подходящей категорией из списка: {cats_list}. Если расход явно не относится ни к одной категории или категория не указана вообще (например, "потратил 5000"), укажи "Не определена".
4. Сформируй краткое описание (например, "Пицца", "Такси", "Кофе", "Наушники").
5. Укажи confidence от 0.0 до 1.0 (насколько ты уверен в категории и сумме).
6. Верни СТРОГО валидный JSON без markdown-разметки (```json ```).

JSON формат:
{{
  "is_expense": true,
  "amount": 2500.0,
  "currency": "{user_currency}",
  "category": "Еда",
  "description": "пицца",
  "date": "{today_str}",
  "confidence": 0.95
}}

Если текст вообще не является расходом (например, приветствие или абстрактный вопрос), верни:
{{"is_expense": false, "confidence": 0.0}}"""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text},
                ],
                temperature=0.1,
            )

            content = response.choices[0].message.content or ""
            cleaned = content.strip()
            # Strip markdown codeblocks if model returned them
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
                cleaned = cleaned.strip()

            data = json.loads(cleaned)
            logger.info(f"xAI Grok parsed expense: {data}")
            return data
        except Exception as e:
            logger.error(f"Error calling xAI Grok API in parse_expense: {e}", exc_info=True)
            return None

    async def analyze_finances(
        self,
        stats_data: dict[str, Any],
        user_currency: str = "KZT",
    ) -> Optional[str]:
        """
        Generate smart financial analysis & practical recommendations based on aggregated statistics.
        Does NOT give professional investment advice.
        """
        if not self.client:
            return (
                "💡 **AI-анализ**\n\n"
                "Для включения расширенного AI-анализа с помощью модели Grok 4.6 "
                "укажите `XAI_API_KEY` в файле конфигурации `.env`."
            )

        system_prompt = """Ты — Finance AI, доброжелательный и профессиональный финансовый ассистент.
Твоя задача — проанализировать агрегированную финансовую статистику пользователя и дать ёмкий, структурированный, полезный отчёт.

Правила:
1. Пиши на русском языке, живо, лаконично и по делу.
2. Используй эмодзи и читаемое форматирование Telegram (жирный шрифт).
3. Структура ответа:
   - 📊 Краткий общий вывод по тратам
   - ⚠️ Главные зоны риска / потенциально избыточные расходы (назови топ-категории и их % от бюджета)
   - 💡 2–4 конкретных, практических и реалистичных совета для экономии и оптимизации
4. Не используй общие фразы или клише. Опирайся строго на предоставленные цифры.
5. Не выдавай профессиональные инвестиционные консультации."""

        user_prompt = f"Вот агрегированная статистика пользователя за период:\n{json.dumps(stats_data, ensure_ascii=False, indent=2)}\nВалюта: {user_currency}"

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Error calling xAI Grok API in analyze_finances: {e}", exc_info=True)
            return (
                "⚠️ Не удалось получить AI-анализ из-за временной ошибки соединения с сервисом xAI. "
                "Пожалуйста, попробуйте чуть позже."
            )

    async def answer_finance_question(
        self,
        question: str,
        context_data: dict[str, Any],
        user_currency: str = "KZT",
    ) -> Optional[str]:
        """Answer arbitrary user financial questions with local context."""
        if not self.client:
            return None

        system_prompt = f"""Ты — Finance AI, персональный помощник по личным финансам.
Ответь на вопрос пользователя, используя контекст его расходов и бюджета.
Валюта пользователя: {user_currency}

Контекст финансов пользователя:
{json.dumps(context_data, ensure_ascii=False, indent=2)}

Правила:
- Отвечай кратко, доброжелательно и по делу.
- Если вопрос касается конкретных цифр из контекста — используй их точно.
- Не выдавай инвестиционных советов."""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question},
                ],
                temperature=0.3,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Error calling xAI Grok API in answer_finance_question: {e}", exc_info=True)
            return None
