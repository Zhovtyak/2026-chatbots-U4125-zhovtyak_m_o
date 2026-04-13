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
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)
# Hide verbose transport logs to avoid printing Telegram API URLs with token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


storage = SQLiteStorage(filepath="data/storage.db")
classifier = RuleBasedIntentClassifier()
processor = MessageProcessor(storage=storage, classifier=classifier)
WEBHOOK_PATH = "webhook"


def _truncate(text: str, limit: int = 160) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}..."


def log_user_message(update: Update) -> None:
    if not update.message or not update.effective_chat:
        return
    text = update.message.text or "<non-text message>"
    logger.info("User chat_id=%s -> %s", update.effective_chat.id, _truncate(text))


async def reply_with_log(update: Update, text: str) -> None:
    if not update.effective_message or not update.effective_chat:
        return
    logger.info("Bot  chat_id=%s <- %s", update.effective_chat.id, _truncate(text))
    await update.effective_message.reply_text(text)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    log_user_message(update)
    text = (
        "Привет. Я ассистент для задач, заметок, событий и напоминаний.\n"
        "Также могу показать погоду: 'погода в Москве'.\n"
        "Отправьте сообщение в формате 'задача: ...' или используйте /help."
    )
    await reply_with_log(update, text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    log_user_message(update)
    await reply_with_log(update, HELP_TEXT)


async def list_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    log_user_message(update)
    chat_id = update.effective_chat.id
    await reply_with_log(update, format_summary(storage.summary(chat_id)))


async def list_category(update: Update, context: ContextTypes.DEFAULT_TYPE, category: str) -> None:
    if not update.message or not update.effective_chat:
        return
    log_user_message(update)
    chat_id = update.effective_chat.id
    items = storage.list_category(chat_id, category)
    await reply_with_log(update, format_category(category, items))


async def tasks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "tasks")


async def notes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "notes")


async def events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "events")


async def reminders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await list_category(update, context, "reminders")


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    log_user_message(update)
    chat_id = update.effective_chat.id
    storage.clear_user_data(chat_id)
    await reply_with_log(update, "Ваши данные очищены.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not update.message.text:
        return
    log_user_message(update)
    chat_id = update.effective_chat.id
    user_text = update.message.text

    response = processor.process(chat_id, user_text)
    await reply_with_log(update, response)


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    log_user_message(update)
    await reply_with_log(update, "Команда не распознана. Используйте /help.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unexpected error while handling update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await reply_with_log(
                update,
                "Произошла ошибка при обработке запроса. Попробуйте ещё раз."
            )
        except Exception:
            logger.exception("Failed to notify user about error")


def resolve_webhook_url(base_url: str, path: str = WEBHOOK_PATH) -> str:
    cleaned_base = base_url.rstrip("/")
    cleaned_path = path.strip("/")
    if cleaned_base.endswith(f"/{cleaned_path}"):
        return cleaned_base
    return f"{cleaned_base}/{cleaned_path}"


def main() -> None:
    load_dotenv()
    token = os.getenv("BOT_TOKEN")
    webhook_base = os.getenv("WEBHOOK_URL")
    port_str = os.getenv("PORT", "8000")

    if not token:
        raise RuntimeError("BOT_TOKEN не задан. Создайте .env на основе .env.example")
    if not webhook_base:
        raise RuntimeError("WEBHOOK_URL не задан. Укажите публичный URL от ngrok в .env")
    try:
        port = int(port_str)
    except ValueError as error:
        raise RuntimeError("PORT должен быть целым числом") from error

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
    webhook_url = resolve_webhook_url(webhook_base)
    logger.info("Launch mode: webhook")
    logger.info("Local endpoint: POST /%s", WEBHOOK_PATH)
    logger.info("Webhook server bind: 0.0.0.0:%s", port)
    logger.info("Telegram webhook registration: enabled (URL hidden)")

    application.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path=WEBHOOK_PATH,
        webhook_url=webhook_url,
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
