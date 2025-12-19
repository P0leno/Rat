# RAT Bot - Модульная версия

Модульная структура RAT бота с автоматической загрузкой компонентов с GitHub.

## Структура проекта

```
Rat/
├── bot/              # Модуль бота
│   ├── __init__.py
│   ├── main.py       # Основной файл бота
│   ├── config.py     # Конфигурация
│   ├── database.py   # База данных
│   ├── ws_server.py  # WebSocket сервер
│   └── keyboards.py  # Клавиатуры
├── client/           # Модуль клиента
│   ├── __init__.py
│   ├── agent.py      # Агент клиента
│   └── requirements.txt
├── download.py        # Скрипт загрузки с GitHub
├── setup.py          # Скрипт установки
├── run_bot.py        # Запуск бота
├── run_client.py     # Запуск клиента
└── requirements.txt   # Зависимости бота
```

## Быстрый старт

### 1. Загрузка компонентов с GitHub

```bash
python download.py https://github.com/YOUR_USERNAME/YOUR_REPO
```

Или используйте setup.py (нужно указать репозиторий в коде):

```bash
python setup.py
```

### 2. Запуск бота

```bash
python run_bot.py
```

или

```bash
python -m bot.main
```

### 3. Запуск клиента

```bash
python run_client.py
```

или

```bash
python -m client.agent
```

## Установка зависимостей

```bash
# Для бота
pip install -r requirements.txt

# Для клиента
pip install -r client/requirements.txt
```

## Настройка

Отредактируйте `bot/config.py`:
- `BOT_TOKEN` - токен Telegram бота
- `FIRST_ADMIN_ID` - ID первого администратора
- `WS_HOST` и `WS_PORT` - настройки WebSocket сервера

## Модульность

Проект полностью модульный:
- **bot/** - все компоненты бота изолированы
- **client/** - все компоненты клиента изолированы
- Каждый модуль имеет свой `__init__.py`
- Импорты используют относительные пути

## Автоматическая загрузка

Скрипт `download.py` автоматически:
1. Скачивает все файлы с GitHub
2. Создает необходимые директории
3. Устанавливает зависимости

Использование:
```bash
python download.py <github_repo_url> [branch]
```

Пример:
```bash
python download.py https://github.com/user/rat-bot main
```

