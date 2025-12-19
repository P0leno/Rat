# Инструкция по установке

## Автоматическая установка с GitHub

### Вариант 1: Использование download.py (рекомендуется)

1. Скачайте только `download.py` с GitHub
2. Запустите:
```bash
python download.py https://github.com/YOUR_USERNAME/YOUR_REPO
```

Скрипт автоматически:
- Скачает все файлы проекта
- Создаст необходимые папки
- Установит зависимости

### Вариант 2: Ручная установка

1. Клонируйте репозиторий:
```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO
cd YOUR_REPO
```

2. Установите зависимости:
```bash
pip install -r requirements.txt
pip install -r client/requirements.txt
```

## Запуск

### Бот
```bash
python run_bot.py
```
или
```bash
python -m bot.main
```

### Клиент
```bash
python run_client.py
```
или
```bash
python -m client.agent
```

## Настройка

1. Откройте `bot/config.py`
2. Установите:
   - `BOT_TOKEN` - токен вашего Telegram бота
   - `FIRST_ADMIN_ID` - ваш Telegram ID
   - `WS_HOST` и `WS_PORT` - настройки сервера

## Структура после установки

```
Rat/
├── bot/              # Модуль бота
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── ws_server.py
│   └── keyboards.py
├── client/           # Модуль клиента
│   ├── agent.py
│   └── requirements.txt
├── database.db       # База данных (создается автоматически)
├── download.py       # Скрипт загрузки
├── run_bot.py        # Запуск бота
└── run_client.py     # Запуск клиента
```

