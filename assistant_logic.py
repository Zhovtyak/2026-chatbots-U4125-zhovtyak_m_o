from __future__ import annotations

import re
from dataclasses import dataclass

from responses import format_category, format_summary, saved_message
from storage import SQLiteStorage
from weather_service import (
    WeatherServiceError,
    detect_weather_intent,
    extract_city,
    format_weather_response,
    get_coordinates,
    get_weather,
)


@dataclass
class Intent:
    action: str
    category: str | None = None
    text: str | None = None
    item_id: int | None = None


class RuleBasedIntentClassifier:
    """Basic intent classifier that can be replaced with AI later."""

    _ADD_PATTERNS = {
        "tasks": [r"^задача\s*:\s*(.+)", r"^task\s*:\s*(.+)", r"^todo\s*:\s*(.+)"],
        "notes": [r"^заметка\s*:\s*(.+)", r"^note\s*:\s*(.+)"],
        "events": [r"^событие\s*:\s*(.+)", r"^event\s*:\s*(.+)"],
        "reminders": [r"^напоминание\s*:\s*(.+)", r"^reminder\s*:\s*(.+)"],
    }

    _LIST_KEYWORDS = {
        "tasks": ("задачи", "task", "todo"),
        "notes": ("заметки", "note"),
        "events": ("события", "event"),
        "reminders": ("напоминания", "reminder"),
    }

    def classify(self, text: str) -> Intent:
        normalized = text.strip().lower()

        if not normalized:
            return Intent(action="empty")

        for category, patterns in self._ADD_PATTERNS.items():
            for pattern in patterns:
                match = re.match(pattern, normalized, flags=re.IGNORECASE)
                if match:
                    return Intent(action="add", category=category, text=match.group(1).strip())

        done_match = re.match(r"^(сделано|done)\s+(\d+)$", normalized)
        if done_match:
            return Intent(action="complete_task", item_id=int(done_match.group(2)))

        if any(word in normalized for word in ("сводка", "всё", "все", "что у меня", "summary")):
            return Intent(action="summary")

        if any(word in normalized for word in ("покажи", "список", "show", "list")):
            for category, keywords in self._LIST_KEYWORDS.items():
                if any(keyword in normalized for keyword in keywords):
                    return Intent(action="list", category=category)
            return Intent(action="summary")

        return Intent(action="unknown")


class MessageProcessor:
    """Orchestrates classification, storage calls and response building."""

    def __init__(self, storage: SQLiteStorage, classifier: RuleBasedIntentClassifier) -> None:
        self.storage = storage
        self.classifier = classifier

    def process(self, chat_id: int, text: str) -> str:
        if detect_weather_intent(text):
            city = extract_city(text)
            if not city:
                return (
                    "Не удалось определить город. "
                    "Попробуйте формат: 'погода в Москве'."
                )

            try:
                coordinates = get_coordinates(city)
                if coordinates is None:
                    return f"Не удалось найти город '{city}'. Проверьте написание."

                latitude = coordinates.get("latitude")
                longitude = coordinates.get("longitude")
                city_name = coordinates.get("city_name", city)

                if latitude is None or longitude is None:
                    return f"Не удалось получить координаты для города '{city}'."

                weather_data = get_weather(float(latitude), float(longitude))
                return format_weather_response(city_name, weather_data)
            except WeatherServiceError as error:
                return str(error)

        intent = self.classifier.classify(text)

        if intent.action == "empty":
            return "Пустое сообщение не обработано. Напишите текст запроса."

        if intent.action == "add" and intent.category and intent.text:
            item = self.storage.add_item(chat_id, intent.category, intent.text)
            return saved_message(intent.category, item)

        if intent.action == "list" and intent.category:
            items = self.storage.list_category(chat_id, intent.category)
            return format_category(intent.category, items)

        if intent.action == "summary":
            return format_summary(self.storage.summary(chat_id))

        if intent.action == "complete_task" and intent.item_id is not None:
            if self.storage.complete_task(chat_id, intent.item_id):
                return f"Задача #{intent.item_id} отмечена как выполненная."
            return f"Не найдена задача с id={intent.item_id}."

        return (
            "Не понял запрос. Используйте формат: '\n"
            "задача: ...\nзаметка: ...\nсобытие: ...\nнапоминание: ...\n"
            "или напишите 'покажи задачи'."
        )
