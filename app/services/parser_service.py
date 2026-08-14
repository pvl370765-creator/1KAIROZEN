"""Smart Expense Parser with local heuristics and Grok 4.6 AI fallback."""

import logging
import re
from datetime import date, timedelta
from typing import Any, Optional
from app.services.ai_service import AIService
from app.utils.validators import validate_amount

logger = logging.getLogger(__name__)

# Keyword mappings to standard categories
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Еда": [
        "еда", "еду", "продукты", "обед", "ужин", "завтрак", "кофе", "пицца", "пиццу",
        "бургер", "суши", "ресторан", "столовая", "шаурма", "шаурму", "мак", "kfc",
        "чай", "выпечка", "батон", "молоко", "хлеб", "мясо", "сыр", "фрукты", "овощи",
        "кафе", "донер", "додо", "лагман", "плов", "бургеры", "пирожок", "вкусняшки",
        "мороженое", "шоколад", "вода", "сок", "доставка еды", "glovo", "chocofood",
    ],
    "Транспорт": [
        "такси", "бензин", "метро", "автобус", "проезд", "парковка", "парковку",
        "самокат", "яндекс такси", "uber", "каршеринг", "индрайвер", "indriver",
        "заправка", "газ", "топливо", "дизель", "шиномонтаж", "мойка", "автомойка",
        "онай", "onay", "проездной", "троллейбус",
    ],
    "Покупки": [
        "покупки", "покупка", "одежда", "одежду", "кроссовки", "обувь", "штаны",
        "куртка", "куртку", "маркетплейс", "ozon", "wildberries", "каспи", "kaspi",
        "наушники", "техника", "технику", "телефон", "чехол", "футболка", "джинсы",
        "ноутбук", "клавиатура", "мышка", "часы", "шопинг", "шоппинг", "заказ",
    ],
    "Развлечения": [
        "кино", "игры", "игра", "steam", "кинотеатр", "боулинг", "кальян", "бар",
        "клуб", "концерт", "билет", "билеты", "развлечения", "досуг", "плейстейшн",
        "playstation", "xbox", "караоке", "квест", "бильярд", "аттракционы", "парк",
    ],
    "Учёба": [
        "учёба", "учеба", "курсы", "курс", "книги", "книга", "книгу", "репетитор",
        "обучение", "универ", "тетради", "лекция", "школа", "уроки", "семинар",
        "вебинар", "учебник", "канцтовары",
    ],
    "Дом": [
        "дом", "аренда", "аренду", "коммуналка", "коммуналку", "жкх", "ремонт",
        "мебель", "посуда", "посуду", "икеа", "ikea", "leroy", "леруа", "уборка",
        "клининг", "свет", "отопление", "интернет", "wifi", "вайфай", "бытовая химия",
        "порошок", "квартира", "квартиру",
    ],
    "Здоровье": [
        "здоровье", "аптека", "аптеку", "лекарства", "таблетки", "врач", "врача",
        "больница", "зубы", "стоматолог", "стоматолога", "анализы", "витамины",
        "массаж", "спортзал", "фитнес", "абонемент", "тренировка", "линзы", "очки",
    ],
    "Подписки": [
        "подписки", "подписка", "подписку", "spotify", "netflix", "youtube",
        "telegram premium", "премиум", "icloud", "яндекс плюс", "apple", "chatgpt",
        "google one", "кинопоиск",
    ],
    "Работа": [
        "работа", "работу", "налоги", "налог", "канцелярия", "софт", "сервер",
        "хостинг", "домен", "реклама", "рекламу", "таргет", "инструменты", "офис",
    ],
    "Путешествия": [
        "путешествия", "путешествие", "отель", "гостиница", "гостиницу", "самолет",
        "поезд", "виза", "визу", "тур", "авиабилеты", "жд билеты", "airbnb",
        "booking", "отпуск", "экскурсия", "паспорт",
    ],
    "Подарки": [
        "подарки", "подарок", "цветы", "букет", "донат", "пожертвование",
        "день рождения", "др", "праздник", "свадьба",
    ],
}


class ParserService:
    """Service that orchestrates local rule matching and Grok 4.6 AI parsing."""

    def __init__(self, ai_service: Optional[AIService] = None) -> None:
        self.ai_service = ai_service or AIService()

    def _parse_date_heuristic(self, text_lower: str) -> tuple[date, str]:
        """Extract relative date like 'вчера', 'позавчера' and clean the string."""
        today = date.today()
        if "позавчера" in text_lower:
            cleaned = text_lower.replace("позавчера", "").strip()
            return today - timedelta(days=2), cleaned
        if "вчера" in text_lower:
            cleaned = text_lower.replace("вчера", "").strip()
            return today - timedelta(days=1), cleaned
        if "сегодня" in text_lower:
            cleaned = text_lower.replace("сегодня", "").strip()
            return today, cleaned
        return today, text_lower

    def _parse_local_rule(
        self, text: str, user_currency: str, available_categories: list[dict[str, str]]
    ) -> Optional[dict[str, Any]]:
        """
        Fast local regex/heuristic parser.
        Supports:
        - "2500 еда", "еда 2500", "кофе 1200", "такси 1800", "потратил 3000 на кино"
        - "купил пиццу за 4500", "вчера кофе 1500"
        - "2500" or "потратил 2500" (amount found, category None)
        """
        raw_clean = text.strip()
        expense_date, text_clean = self._parse_date_heuristic(raw_clean.lower())

        # Clean noise words
        noise_words = [
            "потратил", "потратила", "купил", "купила", "оплатил", "оплатила",
            "заплатил", "заплатила", "взял", "взяла", "за", "на", "в", "рублей",
            "тенге", "тг", "kzt", "usd", "eur", "rub", "₸", "$", "€", "₽",
        ]
        words = text_clean.split()
        filtered_words = [w for w in words if w not in noise_words]
        reconstructed = " ".join(filtered_words)

        # Look for numbers (amounts)
        # Match integers or floats like 2500, 2 500, 1500.50
        num_matches = list(re.finditer(r"\b\d+(?:[\s.,]\d{1,2})?\b", reconstructed.replace(" ", "")))
        if not num_matches:
            # Try finding standalone numbers in raw text
            num_matches = list(re.finditer(r"\b\d+(?:[.,]\d{1,2})?\b", text_clean))

        if not num_matches:
            return None

        # Take the most prominent number as amount
        amount_str = num_matches[0].group(0)
        is_valid, amount, _ = validate_amount(amount_str)
        if not is_valid or amount is None:
            return None

        # Remove the number to extract the description/category keyword
        desc_text = re.sub(r"\b\d+(?:[\s.,]\d{1,2})?\b", "", text_clean).strip()
        desc_text = " ".join([w for w in desc_text.split() if w not in noise_words])

        if not desc_text:
            # Only amount provided! Category needs to be chosen by user.
            return {
                "is_expense": True,
                "amount": amount,
                "currency": user_currency,
                "category": None,
                "description": "Расход",
                "date": expense_date.strftime("%Y-%m-%d"),
                "confidence": 1.0,
            }

        # Check matched category by keywords
        detected_category = None
        for cat_name, kw_list in CATEGORY_KEYWORDS.items():
            for kw in kw_list:
                if re.search(rf"\b{re.escape(kw)}\b", desc_text) or kw in desc_text:
                    detected_category = cat_name
                    break
            if detected_category:
                break

        # Check custom categories provided in available_categories
        if not detected_category:
            for cat in available_categories:
                c_name = cat["name"].lower()
                if c_name in desc_text:
                    detected_category = cat["name"]
                    break

        # Format clean description
        description = desc_text.capitalize() if desc_text else (detected_category or "Расход")

        return {
            "is_expense": True,
            "amount": amount,
            "currency": user_currency,
            "category": detected_category,
            "description": description,
            "date": expense_date.strftime("%Y-%m-%d"),
            "confidence": 0.95 if detected_category else 0.5,
        }

    async def parse(
        self,
        text: str,
        user_currency: str = "KZT",
        available_categories: Optional[list[dict[str, str]]] = None,
    ) -> Optional[dict[str, Any]]:
        """
        Parse user message into structured expense data.
        1. Tries fast local parser.
        2. If ambiguous or complex, falls back to Grok 4.6 AI parser.
        3. Validates and post-processes results.
        """
        cats = available_categories or []
        local_result = self._parse_local_rule(text, user_currency, cats)

        # If local rule extracted an amount and identified category with high confidence, use it immediately
        if local_result and local_result.get("amount") is not None:
            if local_result.get("category") is not None:
                return local_result
            # If no category and text is very short (e.g. "2500" or "потратил 5000"), return with category=None
            if len(text.strip().split()) <= 2:
                return local_result

        # For multi-word / complex natural language, invoke Grok 4.6
        cat_names = [c["name"] for c in cats]
        ai_result = await self.ai_service.parse_expense(
            text=text,
            user_currency=user_currency,
            categories=cat_names,
        )

        if ai_result and ai_result.get("is_expense") and ai_result.get("amount"):
            # Validate amount
            is_valid, valid_amount, _ = validate_amount(ai_result["amount"])
            if is_valid and valid_amount:
                ai_result["amount"] = valid_amount
                # Ensure date is valid format
                if not ai_result.get("date"):
                    ai_result["date"] = date.today().strftime("%Y-%m-%d")
                return ai_result

        # Fallback to local result if AI failed or returned None
        return local_result
