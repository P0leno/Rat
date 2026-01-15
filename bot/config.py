import os

# Telegram Bot
BOT_TOKEN = os.getenv("BOT_TOKEN", "7580573543:AAGh4PUew4b1Lbso2jOgXrMe_j9uDtg1mc8")

# WebSocket Server
WS_HOST = os.getenv("WS_HOST", "0.0.0.0")
WS_PORT = int(os.getenv("WS_PORT", "8765"))

# PostgreSQL Database
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "rat_db")
DB_USER = os.getenv("DB_USER", "rat_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "rat_password")
DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "10"))
DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "100"))

# Legacy SQLite path (for migration)
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

# Redis Cache
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)

# Cache TTL (seconds)
CACHE_TTL_PC_STATUS = 10
CACHE_TTL_PC_INFO = 60
CACHE_TTL_ADMIN = 300
CACHE_TTL_SETTINGS = 600
CACHE_TTL_USER = 3600

# Encryption
DEFAULT_ENCRYPTION_KEY = "qnfjdkslvhe1mdskaiem2mf4kj5ls81f"

# Stream Settings
STREAM_QUALITY = "720p"
STREAM_FPS = 30

# First Admin
FIRST_ADMIN_ID = 6252527489

# Logging
LOG_FILE = "bot_logs.log"

# Version Management
VERSION_FILE = os.path.join(os.path.dirname(__file__), "version.txt")
CLIENT_VERSION_FILE = os.path.join(os.path.dirname(__file__), "..", "client", "version.txt")
UPDATE_CHECK_INTERVAL = 3600  # 1 hour in seconds
ROLLBACK_TIMEOUT = 30  # seconds

# GitHub Configuration
GITHUB_REPO = os.getenv("GITHUB_REPO", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
MODULES_DIR = os.path.join(os.path.dirname(__file__), "modules")
COMPILED_DIR = os.path.join(os.path.dirname(__file__), "compiled")

# PyInstaller Configuration
PYINSTALLER_PATH = os.getenv("PYINSTALLER_PATH", "pyinstaller")
