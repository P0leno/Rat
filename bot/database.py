import aiosqlite
import asyncio
from datetime import datetime
from bot.config import DB_PATH


async def init_db():
    """Инициализация базы данных"""
    async with aiosqlite.connect(DB_PATH) as db:
        # Таблица админов
        await db.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                added_by INTEGER,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Таблица пользователей (для логирования)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_activity TIMESTAMP
            )
        ''')
        
        # Таблица ПК
        await db.execute('''
            CREATE TABLE IF NOT EXISTS pcs (
                pc_id TEXT PRIMARY KEY,
                ip_address TEXT,
                name TEXT,
                os_info TEXT,
                cpu_info TEXT,
                gpu_info TEXT,
                ram_total TEXT,
                disks_info TEXT,
                devices_info TEXT,
                last_online TIMESTAMP,
                is_online INTEGER DEFAULT 0,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Таблица логов
        await db.execute('''
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                pc_id TEXT,
                action TEXT,
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Настройки
        await db.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        await db.commit()


async def add_admin(user_id: int, username: str, added_by: int = None):
    """Добавить админа"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT OR REPLACE INTO admins (user_id, username, added_by) VALUES (?, ?, ?)',
            (user_id, username, added_by)
        )
        await db.commit()


async def remove_admin(user_id: int):
    """Удалить админа"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM admins WHERE user_id = ?', (user_id,))
        await db.commit()


async def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь админом"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            'SELECT user_id FROM admins WHERE user_id = ?', (user_id,)
        )
        return await cursor.fetchone() is not None


async def get_all_admins():
    """Получить список всех админов"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT * FROM admins')
        return await cursor.fetchall()


async def log_user(user_id: int, username: str, first_name: str, last_name: str):
    """Записать пользователя"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT OR REPLACE INTO users (user_id, username, first_name, last_name, last_activity)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, username, first_name, last_name, datetime.now()))
        await db.commit()


async def get_all_users():
    """Получить всех пользователей"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT * FROM users ORDER BY registered_at ASC')
        return await cursor.fetchall()


async def add_pc(pc_id: str, ip_address: str, pc_info: dict):
    """Добавить или обновить ПК"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT OR REPLACE INTO pcs 
            (pc_id, ip_address, name, os_info, cpu_info, gpu_info, ram_total, disks_info, devices_info, last_online, is_online)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        ''', (
            pc_id,
            ip_address,
            pc_info.get('name', ip_address),
            pc_info.get('os_info', ''),
            pc_info.get('cpu_info', ''),
            pc_info.get('gpu_info', ''),
            pc_info.get('ram_total', ''),
            pc_info.get('disks_info', ''),
            pc_info.get('devices_info', ''),
            datetime.now()
        ))
        await db.commit()


async def update_pc_status(pc_id: str, is_online: bool):
    """Обновить статус ПК"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'UPDATE pcs SET is_online = ?, last_online = ? WHERE pc_id = ?',
            (1 if is_online else 0, datetime.now(), pc_id)
        )
        await db.commit()


async def get_all_pcs():
    """Получить все ПК"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM pcs')
        return await cursor.fetchall()


async def get_pc(pc_id: str):
    """Получить ПК по ID"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM pcs WHERE pc_id = ?', (pc_id,))
        return await cursor.fetchone()


async def rename_pc(pc_id: str, new_name: str):
    """Переименовать ПК"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('UPDATE pcs SET name = ? WHERE pc_id = ?', (new_name, pc_id))
        await db.commit()


async def delete_pc(pc_id: str):
    """Удалить ПК из БД"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM pcs WHERE pc_id = ?', (pc_id,))
        await db.execute('DELETE FROM logs WHERE pc_id = ?', (pc_id,))
        await db.commit()


async def pc_exists(pc_id: str) -> bool:
    """Проверить существует ли ПК в БД"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT pc_id FROM pcs WHERE pc_id = ?', (pc_id,))
        return await cursor.fetchone() is not None


async def add_log(user_id: int, pc_id: str, action: str, details: str = ""):
    """Добавить запись в лог"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT INTO logs (user_id, pc_id, action, details) VALUES (?, ?, ?, ?)',
            (user_id, pc_id, action, details)
        )
        await db.commit()


async def get_logs(limit: int = 100):
    """Получить логи"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            'SELECT * FROM logs ORDER BY timestamp DESC LIMIT ?', (limit,)
        )
        return await cursor.fetchall()


async def get_setting(key: str, default=None):
    """Получить настройку"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT value FROM settings WHERE key = ?', (key,))
        row = await cursor.fetchone()
        return row[0] if row else default


async def set_setting(key: str, value: str):
    """Установить настройку"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)',
            (key, value)
        )
        await db.commit()


async def export_db():
    """Экспортировать БД в байты"""
    with open(DB_PATH, 'rb') as f:
        return f.read()


async def delete_db():
    """Удалить БД"""
    import os
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)


async def recreate_db():
    """Пересоздать БД"""
    await delete_db()
    await init_db()
