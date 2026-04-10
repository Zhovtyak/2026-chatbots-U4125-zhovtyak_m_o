from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from assistant_logic import MessageProcessor, RuleBasedIntentClassifier
from responses import HELP_TEXT, format_category, format_summary
from storage import SQLiteStorage


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


storage = SQLiteStorage(filepath="data/storage.db")
classifier = RuleBasedIntentClassifier()
processor = MessageProcessor(storage=storage, classifier=classifier)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "Привет. Я ассистент для задач, заметок, событий и напоминаний.\n"
        "Также могу показать погоду: 'погода в Москве'.\n"
        "Отправьте сообщение в формате 'задача: ...' или используйте /help."
    )
    await update.message.reply_text(text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT)


async def list_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    await update.message.reply_text(format_summary(storage.summary(chat_id)))


async def list_category(update: Update, context: ContextTypes.DEFAULT_TYPE, category: str) -> None:
    chat_id = update.effective_chat.id
    items = storage.list_category(chat_id, category)
    await update.message.reply_text(format_category(category, items))


async def tasks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "tasks")


async def notes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "notes")


async def events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "events")


async def reminders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "reminders")


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    storage.clear_user_data(chat_id)
    await update.message.reply_text("Ваши данные очищены.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user_text = update.message.text

    response = processor.process(chat_id, user_text)
    await update.message.reply_text(response)


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Команда не распознана. Используйте /help.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unexpected error while handling update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(
            "Произошла ошибка при обработке запроса. Попробуйте ещё раз."
        )


def main() -> None:
    load_dotenv()
    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError("BOT_TOKEN не задан. Создайте .env на основе .env.example")

    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("list", list_all))
    application.add_handler(CommandHandler("tasks", tasks))
    application.add_handler(CommandHandler("notes", notes))
    application.add_handler(CommandHandler("events", events))
    application.add_handler(CommandHandler("reminders", reminders))
    application.add_handler(CommandHandler("clear", clear))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    application.add_error_handler(error_handler)
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
