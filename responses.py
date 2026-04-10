from __future__ import annotations

from typing import Iterable

from storage import StoredItem


CATEGORY_TITLES = {
    "tasks": "Задачи",
    "notes": "Заметки",
    "events": "События",
    "reminders": "Напоминания",
}


HELP_TEXT = (
    "Команды:\n"
    "/start - приветствие\n"
    "/help - подсказка\n"
    "/list - сводка по всем категориям\n"
    "/tasks - список задач\n"
    "/notes - список заметок\n"
    "/events - список событий\n"
    "/reminders - список напоминаний\n"
    "/clear - очистить все ваши данные\n\n"
    "Примеры сообщений:\n"
    "задача: дописать лабораторную\n"
    "заметка: идея по архитектуре\n"
    "событие: созвон в пятницу в 18:00\n"
    "напоминание: отправить отчёт завтра\n"
    "покажи задачи\n"
    "сделано 1\n\n"
    "Погода:\n"
    "какая погода в Москве\n"
    "погода в Берлине\n"
    "покажи прогноз в Тбилиси"
)


def format_item(item: StoredItem, *, show_done: bool = False) -> str:
    if show_done:
        status = "✅" if item.done else "⬜"
        return f"{status} [{item.item_id}] {item.text}"
    return f"[{item.item_id}] {item.text}"


def format_category(category: str, items: Iterable[StoredItem]) -> str:
    title = CATEGORY_TITLES[category]
    items = list(items)

    if not items:
        return f"{title}: пока пусто."

    lines = [f"{title}:"]
    for item in items:
        lines.append(f"- {format_item(item, show_done=(category == 'tasks'))}")
    return "\n".join(lines)


def format_summary(data: dict[str, list[StoredItem]]) -> str:
    blocks = [
        format_category("tasks", data["tasks"]),
        format_category("notes", data["notes"]),
        format_category("events", data["events"]),
        format_category("reminders", data["reminders"]),
    ]
    return "\n\n".join(blocks)


def saved_message(category: str, item: StoredItem) -> str:
    title = CATEGORY_TITLES[category]
    return f"Сохранено в раздел '{title}': {format_item(item)}"
