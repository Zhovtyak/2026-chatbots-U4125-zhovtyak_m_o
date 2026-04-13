# Telegram-бот ассистент (Webhook + ngrok)

## Описание

Это существующий учебный Telegram-бот на `python-telegram-bot`, доработанный для запуска через **webhook** вместо polling.

Бот продолжает выполнять старую логику:
- задачи, заметки, события, напоминания (SQLite);
- погодные запросы через Open-Meteo;
- команды `/start`, `/help`, `/list`, `/tasks`, `/notes`, `/events`, `/reminders`, `/clear`.

Новая часть для деплоя:
- локальный HTTP endpoint `http://localhost:<PORT>/webhook`;
- доступ извне через `ngrok`;
- конфигурация через `.env` (`BOT_TOKEN`, `WEBHOOK_URL`, `PORT`).

## Стек

- Python 3.10+
- `python-telegram-bot[webhooks]`
- `python-dotenv`
- `requests`
- SQLite (`sqlite3` из стандартной библиотеки)

## Структура

- `bot.py` — запуск бота и webhook-сервера, хендлеры Telegram, логирование, обработка ошибок.
- `assistant_logic.py` — основная логика сообщений.
- `storage.py` — хранение данных (`data/storage.db`).
- `weather_service.py` — работа с Open-Meteo.
- `responses.py` — текстовые шаблоны.
- `.env.example` — пример переменных окружения.
- `requirements.txt` — зависимости.

## Установка

1. Создайте и активируйте виртуальное окружение:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Установите зависимости:

```bash
pip install -r requirements.txt
```

## Настройка `.env`

1. Создайте файл `.env`:

```bash
cp .env.example .env
```

2. Заполните переменные:

```env
BOT_TOKEN=your_bot_token_here
WEBHOOK_URL=https://your-ngrok-url.ngrok-free.app
PORT=8000
```

Важно:
- `BOT_TOKEN` — токен от `@BotFather`.
- `WEBHOOK_URL` — публичный URL от `ngrok` (рекомендуется указывать **без** `/webhook`).
- `PORT` — локальный порт, на котором поднимется HTTP endpoint `/webhook`.

## Запуск через webhook и ngrok

1. Запустите `ngrok` в отдельном терминале:

```bash
ngrok http 8000
```

2. Скопируйте HTTPS URL из вывода `ngrok`, например:

```text
https://abc12345.ngrok-free.app
```

3. Запишите этот URL в `.env` как `WEBHOOK_URL`.

4. Запустите бота:

```bash
python3 bot.py
```

После запуска бот поднимет локальный endpoint:
- `POST /webhook`

и попытается зарегистрировать webhook в Telegram автоматически.

## Установка webhook вручную (опционально)

Если нужно установить webhook вручную, используйте браузер или `curl`.

### Вариант 1: через браузер

Откройте URL (подставьте ваш токен и домен):

```text
https://api.telegram.org/bot<BOT_TOKEN>/setWebhook?url=<WEBHOOK_URL>/webhook
```

### Вариант 2: через curl

```bash
curl -X POST "https://api.telegram.org/bot$BOT_TOKEN/setWebhook" \
  -d "url=$WEBHOOK_URL/webhook"
```

## Проверка, что всё работает

1. Проверьте webhook:

```bash
curl "https://api.telegram.org/bot$BOT_TOKEN/getWebhookInfo"
```

В поле `url` должен быть ваш адрес вида:
- `https://...ngrok-free.app/webhook`

2. Напишите боту в Telegram:
- `/start`
- `задача: оформить отчёт`
- `погода в Москве`

3. Убедитесь, что в консоли `bot.py` идут логи входящих сообщений и нет ошибок.

## Полезно знать

- При каждом новом запуске `ngrok` URL обычно меняется. После смены URL:
1. Обновите `WEBHOOK_URL` в `.env`.
2. Перезапустите бота.
3. При необходимости заново выполните `setWebhook`.

- Если нужно отключить webhook и очистить его:

```bash
curl -X POST "https://api.telegram.org/bot$BOT_TOKEN/deleteWebhook"
```
