# Конфигурация бота
BOT_TOKEN = "7580573543:AAGh4PUew4b1Lbso2jOgXrMe_j9uDtg1mc8"

# WebSocket сервер
WS_HOST = "0.0.0.0"
WS_PORT = 8765

# База данных
import os
# База данных в корне проекта
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database.db")

# Шифрование файлов (по умолчанию)
DEFAULT_ENCRYPTION_KEY = "qnfjdkslvhe1mdskaiem2mf4kj5ls81f"

# Стриминг
STREAM_QUALITY = "720p"
STREAM_FPS = 30

# Первый админ (добавь свой Telegram ID)
FIRST_ADMIN_ID = 6252527489  # Установи свой ID при первом запуске

# Логирование
LOG_FILE = "bot_logs.log"
