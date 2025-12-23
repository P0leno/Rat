import aiosqlite
import asyncio
from datetime import datetime
from bot.config import DB_PATH

async def init_db():
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute()

        await db.execute()

        await db.execute()

        await db.execute()

        await db.execute()

        await db.commit()

async def add_admin(user_id: int, username: str, added_by: int = None):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT OR REPLACE INTO admins (user_id, username, added_by) VALUES (?, ?, ?)',
            (user_id, username, added_by)
        )
        await db.commit()

async def remove_admin(user_id: int):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM admins WHERE user_id = ?', (user_id,))
        await db.commit()

async def is_admin(user_id: int) -> bool:
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            'SELECT user_id FROM admins WHERE user_id = ?', (user_id,)
        )
        return await cursor.fetchone() is not None

async def get_all_admins():
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT * FROM admins')
        return await cursor.fetchall()

async def log_user(user_id: int, username: str, first_name: str, last_name: str):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(, (user_id, username, first_name, last_name, datetime.now()))
        await db.commit()

async def get_all_users():
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT * FROM users ORDER BY registered_at ASC')
        return await cursor.fetchall()

async def add_pc(pc_id: str, ip_address: str, pc_info: dict):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(, (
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
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'UPDATE pcs SET is_online = ?, last_online = ? WHERE pc_id = ?',
            (1 if is_online else 0, datetime.now(), pc_id)
        )
        await db.commit()

async def get_all_pcs():
        async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM pcs')
        return await cursor.fetchall()

async def get_pc(pc_id: str):
        async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute('SELECT * FROM pcs WHERE pc_id = ?', (pc_id,))
        return await cursor.fetchone()

async def rename_pc(pc_id: str, new_name: str):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('UPDATE pcs SET name = ? WHERE pc_id = ?', (new_name, pc_id))
        await db.commit()

async def delete_pc(pc_id: str):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM pcs WHERE pc_id = ?', (pc_id,))
        await db.execute('DELETE FROM logs WHERE pc_id = ?', (pc_id,))
        await db.commit()

async def pc_exists(pc_id: str) -> bool:
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT pc_id FROM pcs WHERE pc_id = ?', (pc_id,))
        return await cursor.fetchone() is not None

async def add_log(user_id: int, pc_id: str, action: str, details: str = ""):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT INTO logs (user_id, pc_id, action, details) VALUES (?, ?, ?, ?)',
            (user_id, pc_id, action, details)
        )
        await db.commit()

async def get_logs(limit: int = 100):
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            'SELECT * FROM logs ORDER BY timestamp DESC LIMIT ?', (limit,)
        )
        return await cursor.fetchall()

async def get_setting(key: str, default=None):
        async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('SELECT value FROM settings WHERE key = ?', (key,))
        row = await cursor.fetchone()
        return row[0] if row else default

async def set_setting(key: str, value: str):
        async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            'INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)',
            (key, value)
        )
        await db.commit()

async def export_db():
        with open(DB_PATH, 'rb') as f:
        return f.read()

async def delete_db():
        import os
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

async def recreate_db():
        await delete_db()
    await init_db()
