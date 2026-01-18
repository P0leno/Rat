import asyncio
import json
import logging
import sqlite3
import aiosqlite
from datetime import datetime
from typing import Optional, List, Dict, Any
from config import (
    DB_PATH,
    CACHE_TTL_PC_STATUS, CACHE_TTL_PC_INFO, CACHE_TTL_ADMIN, 
    CACHE_TTL_SETTINGS, CACHE_TTL_USER
)
from cache import get_cache, MemoryCache

logger = logging.getLogger(__name__)

class Database:
    _instance: Optional['Database'] = None
    _conn: Optional[aiosqlite.Connection] = None
    _cache: Optional[MemoryCache] = None
    _lock = asyncio.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    async def init(cls) -> 'Database':
        async with cls._lock:
            if cls._conn is None:
                # Ensure directory exists
                import os
                os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
                
                cls._conn = await aiosqlite.connect(
                    DB_PATH, 
                    detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
                )
                cls._conn.row_factory = aiosqlite.Row
                
            if cls._cache is None:
                cls._cache = await get_cache()
                
        return cls()

    @classmethod
    async def close(cls):
        if cls._conn:
            await cls._conn.close()
            cls._conn = None

    def get_conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database not initialized. Call Database.init() first.")
        return self._conn

    def get_cache(self) -> MemoryCache:
        if self._cache is None:
            raise RuntimeError("Cache not initialized. Call Database.init() first.")
        return self._cache

_db: Optional[Database] = None

async def get_db() -> Database:
    global _db
    if _db is None:
        _db = await Database.init()
    return _db

async def init_db():
    db = await get_db()
    conn = db.get_conn()
    
    # Enable Foreign Keys
    await conn.execute("PRAGMA foreign_keys = ON")
    
    # Create Tables
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            added_by INTEGER,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    await conn.execute('''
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
            is_online INTEGER DEFAULT 0,
            last_online TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_test_pc INTEGER DEFAULT 0,
            current_version TEXT,
            last_update_check TIMESTAMP
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            pc_id TEXT,
            action TEXT,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    await conn.execute('''
        CREATE TABLE IF NOT EXISTS dashboard_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            auth_key TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version TEXT UNIQUE NOT NULL,
            version_type TEXT NOT NULL DEFAULT 'client',
            file_path TEXT,
            file_hash TEXT,
            changelog TEXT,
            is_approved INTEGER DEFAULT 0,
            is_testing INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS pc_versions (
            pc_id TEXT NOT NULL,
            version TEXT NOT NULL,
            version_type TEXT NOT NULL DEFAULT 'client',
            installed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_current INTEGER DEFAULT 1,
            PRIMARY KEY (pc_id, version, version_type)
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS modules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module_name TEXT UNIQUE NOT NULL,
            module_type TEXT NOT NULL,
            github_path TEXT,
            version TEXT,
            file_path TEXT,
            file_hash TEXT,
            is_compiled INTEGER DEFAULT 0,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS pc_modules (
            pc_id TEXT NOT NULL,
            module_id INTEGER NOT NULL,
            is_installed INTEGER DEFAULT 0,
            installed_version TEXT,
            installed_at TIMESTAMP,
            PRIMARY KEY (pc_id, module_id),
            FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE
        )
    ''')
    
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS update_rollbacks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pc_id TEXT NOT NULL,
            from_version TEXT NOT NULL,
            to_version TEXT NOT NULL,
            version_type TEXT NOT NULL,
            rollback_reason TEXT,
            rollback_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Indices
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_users_registered ON users(registered_at)')
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_online ON pcs(is_online)')
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_last_online ON pcs(last_online DESC)')
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp DESC)')
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_pc_id ON logs(pc_id)')
    await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_user_id ON logs(user_id)')
    
    await conn.commit()


async def add_admin(user_id: int, username: str, added_by: int = None):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('''
        INSERT INTO admins (user_id, username, added_by, added_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT (user_id) DO UPDATE SET username = ?, added_by = ?
    ''', (user_id, username, added_by, username, added_by))
    await conn.commit()
    
    await cache.set(f"admin:{user_id}", "1", CACHE_TTL_ADMIN)
    await cache.delete("admins:all")


async def remove_admin(user_id: int):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('DELETE FROM admins WHERE user_id = ?', (user_id,))
    await conn.commit()
    
    await cache.delete(f"admin:{user_id}")
    await cache.delete("admins:all")


async def is_admin(user_id: int) -> bool:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"admin:{user_id}")
    if cached is not None:
        return cached == "1"
    
    conn = db.get_conn()
    async with conn.execute('SELECT user_id FROM admins WHERE user_id = ?', (user_id,)) as cursor:
        row = await cursor.fetchone()
    
    is_adm = row is not None
    await cache.set(f"admin:{user_id}", "1" if is_adm else "0", CACHE_TTL_ADMIN)
    return is_adm


async def get_all_admins() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("admins:all")
    if cached is not None:
        return cached
    
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM admins ORDER BY added_at DESC') as cursor:
        rows = await cursor.fetchall()
    
    result = [dict(row) for row in rows]
    await cache.set_json("admins:all", result, CACHE_TTL_ADMIN)
    return result


async def log_user(user_id: int, username: str, first_name: str, last_name: str):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('''
        INSERT INTO users (user_id, username, first_name, last_name, registered_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT (user_id) DO UPDATE SET 
            username = COALESCE(?, users.username),
            first_name = COALESCE(?, users.first_name),
            last_name = COALESCE(?, users.last_name)
    ''', (user_id, username, first_name, last_name, username, first_name, last_name))
    await conn.commit()
    
    await cache.delete("users:all")


async def get_all_users() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("users:all")
    if cached is not None:
        return cached
    
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM users ORDER BY registered_at ASC') as cursor:
        rows = await cursor.fetchall()
    
    result = [dict(row) for row in rows]
    await cache.set_json("users:all", result, CACHE_TTL_USER)
    return result

async def add_pc(pc_id: str, ip_address: str, pc_info: dict):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    name = pc_info.get('name', ip_address)
    os_info = pc_info.get('os_info', '')
    cpu_info = pc_info.get('cpu_info', '')
    gpu_info = pc_info.get('gpu_info', '')
    ram_total = pc_info.get('ram_total', '')
    disks_info = pc_info.get('disks_info', '')
    devices_info = pc_info.get('devices_info', '')

    await conn.execute('''
        INSERT INTO pcs (pc_id, ip_address, name, os_info, cpu_info, gpu_info, 
                       ram_total, disks_info, devices_info, is_online, last_online, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        ON CONFLICT (pc_id) DO UPDATE SET
            ip_address = ?,
            name = COALESCE(?, pcs.name),
            os_info = COALESCE(?, pcs.os_info),
            cpu_info = COALESCE(?, pcs.cpu_info),
            gpu_info = COALESCE(?, pcs.gpu_info),
            ram_total = COALESCE(?, pcs.ram_total),
            disks_info = COALESCE(?, pcs.disks_info),
            devices_info = COALESCE(?, pcs.devices_info),
            is_online = 1,
            last_online = CURRENT_TIMESTAMP
    ''', (
        pc_id, ip_address, name, os_info, cpu_info, gpu_info, ram_total, disks_info, devices_info,
        ip_address, name, os_info, cpu_info, gpu_info, ram_total, disks_info, devices_info
    ))
    await conn.commit()
    
    pc_data = {
        'pc_id': pc_id,
        'ip_address': ip_address,
        'name': name,
        'os_info': os_info,
        'cpu_info': cpu_info,
        'gpu_info': gpu_info,
        'ram_total': ram_total,
        'disks_info': disks_info,
        'devices_info': devices_info,
        'is_online': True
    }
    await cache.set_json(f"pc:{pc_id}", pc_data, CACHE_TTL_PC_INFO)
    await cache.set(f"pc:status:{pc_id}", "1", CACHE_TTL_PC_STATUS)
    await cache.delete("pcs:all")


async def update_pc_status(pc_id: str, is_online: bool):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    online_val = 1 if is_online else 0
    await conn.execute('''
        UPDATE pcs SET is_online = ?, last_online = CURRENT_TIMESTAMP WHERE pc_id = ?
    ''', (online_val, pc_id))
    await conn.commit()
    
    await cache.set(f"pc:status:{pc_id}", "1" if is_online else "0", CACHE_TTL_PC_STATUS)
    await cache.delete(f"pc:{pc_id}")
    await cache.delete("pcs:all")


async def get_all_pcs() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("pcs:all")
    if cached is not None:
        return cached
    
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM pcs ORDER BY last_online DESC') as cursor:
        rows = await cursor.fetchall()
    
    # Convert is_online (0/1) to bool
    result = []
    for row in rows:
        d = dict(row)
        d['is_online'] = bool(d.get('is_online', 0))
        d['is_test_pc'] = bool(d.get('is_test_pc', 0))
        result.append(d)
        
    await cache.set_json("pcs:all", result, CACHE_TTL_PC_INFO)
    return result


async def get_pc(pc_id: str) -> Optional[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json(f"pc:{pc_id}")
    if cached is not None:
        return cached
    
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM pcs WHERE pc_id = ?', (pc_id,)) as cursor:
        row = await cursor.fetchone()
    
    if row is None:
        return None
    
    result = dict(row)
    result['is_online'] = bool(result.get('is_online', 0))
    result['is_test_pc'] = bool(result.get('is_test_pc', 0))
    
    await cache.set_json(f"pc:{pc_id}", result, CACHE_TTL_PC_INFO)
    return result


async def rename_pc(pc_id: str, new_name: str):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('UPDATE pcs SET name = ? WHERE pc_id = ?', (new_name, pc_id))
    await conn.commit()
    
    await cache.delete(f"pc:{pc_id}")
    await cache.delete("pcs:all")


async def delete_pc(pc_id: str):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('DELETE FROM pcs WHERE pc_id = ?', (pc_id,))
    await conn.execute('DELETE FROM logs WHERE pc_id = ?', (pc_id,))
    await conn.commit()
    
    await cache.delete(f"pc:{pc_id}")
    await cache.delete(f"pc:status:{pc_id}")
    await cache.delete("pcs:all")


async def pc_exists(pc_id: str) -> bool:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"pc:exists:{pc_id}")
    if cached is not None:
        return cached == "1"
    
    conn = db.get_conn()
    async with conn.execute('SELECT pc_id FROM pcs WHERE pc_id = ?', (pc_id,)) as cursor:
        row = await cursor.fetchone()
    
    exists = row is not None
    await cache.set(f"pc:exists:{pc_id}", "1" if exists else "0", CACHE_TTL_PC_INFO)
    return exists


async def add_log(user_id: int, pc_id: str, action: str, details: str = ""):
    db = await get_db()
    conn = db.get_conn()
    
    await conn.execute('''
        INSERT INTO logs (user_id, pc_id, action, details, timestamp)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (user_id, pc_id, action, details))
    await conn.commit()

# Skipped batch logs for simplicity, usually unused in main logic or can be looped.
async def add_logs_batch(logs: List[tuple]):
    if not logs: return
    db = await get_db()
    conn = db.get_conn()
    await conn.executemany('''
        INSERT INTO logs (user_id, pc_id, action, details, timestamp)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', logs)
    await conn.commit()

async def get_logs(limit: int = 100) -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    
    async with conn.execute('SELECT * FROM logs ORDER BY timestamp DESC LIMIT ?', (limit,)) as cursor:
        rows = await cursor.fetchall()
    
    return [dict(row) for row in rows]


async def get_logs_by_pc(pc_id: str, limit: int = 50) -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    
    async with conn.execute('SELECT * FROM logs WHERE pc_id = ? ORDER BY timestamp DESC LIMIT ?', (pc_id, limit)) as cursor:
        rows = await cursor.fetchall()
    
    return [dict(row) for row in rows]


async def get_logs_by_user(user_id: int, limit: int = 50) -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    
    async with conn.execute('SELECT * FROM logs WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?', (user_id, limit)) as cursor:
        rows = await cursor.fetchall()
    
    return [dict(row) for row in rows]


async def get_setting(key: str, default=None) -> Optional[str]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"setting:{key}")
    if cached is not None:
        return cached if cached != "__NULL__" else default
    
    conn = db.get_conn()
    async with conn.execute('SELECT value FROM settings WHERE key = ?', (key,)) as cursor:
        row = await cursor.fetchone()
    
    if row is None:
        await cache.set(f"setting:{key}", "__NULL__", CACHE_TTL_SETTINGS)
        return default
    
    value = row['value']
    await cache.set(f"setting:{key}", value, CACHE_TTL_SETTINGS)
    return value


async def set_setting(key: str, value: str):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('''
        INSERT INTO settings (key, value) VALUES (?, ?)
        ON CONFLICT (key) DO UPDATE SET value = ?
    ''', (key, value, value))
    await conn.commit()
    
    await cache.set(f"setting:{key}", value, CACHE_TTL_SETTINGS)


async def delete_setting(key: str):
    db = await get_db()
    conn = db.get_conn()
    cache = db.get_cache()
    
    await conn.execute('DELETE FROM settings WHERE key = ?', (key,))
    await conn.commit()
    
    await cache.delete(f"setting:{key}")

async def get_stats() -> Dict[str, Any]:
    db = await get_db()
    cache = db.get_cache()
    conn = db.get_conn()
    
    cached = await cache.get_json("stats:global")
    if cached is not None: return cached
    
    async with conn.execute('SELECT COUNT(*) FROM users') as cursor:
        users_count = (await cursor.fetchone())[0]
    async with conn.execute('SELECT COUNT(*) FROM admins') as cursor:
        admins_count = (await cursor.fetchone())[0]
    async with conn.execute('SELECT COUNT(*) FROM pcs') as cursor:
        pcs_count = (await cursor.fetchone())[0]
    async with conn.execute('SELECT COUNT(*) FROM pcs WHERE is_online = 1') as cursor:
        pcs_online = (await cursor.fetchone())[0]
    async with conn.execute('SELECT COUNT(*) FROM logs') as cursor:
        logs_count = (await cursor.fetchone())[0]

    stats = {
        'users': users_count, 'admins': admins_count,
        'pcs_total': pcs_count, 'pcs_online': pcs_online, 'logs': logs_count
    }
    await cache.set_json("stats:global", stats, 60)
    return stats


async def cleanup_old_logs(days: int = 30):
    db = await get_db()
    conn = db.get_conn()
    
    # SQLite DATE modifier
    await conn.execute(f"DELETE FROM logs WHERE timestamp < datetime('now', '-{days} days')")
    await conn.commit()

async def vacuum_db():
    db = await get_db()
    conn = db.get_conn()
    await conn.execute('VACUUM')
    await conn.commit()


async def export_db() -> bytes:
    db = await get_db()
    conn = db.get_conn()
    
    export_data = {'users': [], 'admins': [], 'pcs': [], 'logs': [], 'settings': []}
    
    for table in export_data.keys():
        async with conn.execute(f'SELECT * FROM {table}') as cursor:
            rows = await cursor.fetchall()
            export_data[table] = [dict(row) for row in rows]
            
    def json_serializer(obj):
        if isinstance(obj, datetime): return obj.isoformat()
        raise TypeError(f"Object {type(obj)} not serializable")
        
    return json.dumps(export_data, default=json_serializer, indent=2).encode('utf-8')


async def clear_cache():
    db = await get_db()
    cache = db.get_cache()
    # MemoryCache doesn't implementation pattern deletion yet fully efficiently but fine
    await cache.delete_pattern("*")

# Dashboard Users
async def add_dashboard_user(username: str, password_hash: str, auth_key: str, created_by: int):
    db = await get_db()
    conn = db.get_conn()
    await conn.execute('''
        INSERT INTO dashboard_users (username, password, auth_key, created_by, created_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (username, password_hash, auth_key, created_by))
    await conn.commit()

async def delete_dashboard_user(username: str):
    db = await get_db()
    conn = db.get_conn()
    await conn.execute('DELETE FROM dashboard_users WHERE username = ?', (username,))
    await conn.commit()

async def get_all_dashboard_users() -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM dashboard_users ORDER BY created_at DESC') as cursor:
        rows = await cursor.fetchall()
    return [dict(row) for row in rows]

async def get_dashboard_user_by_username(username: str) -> Optional[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM dashboard_users WHERE username = ?', (username,)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None


# Version Management
async def get_current_version(version_type: str = "client") -> Optional[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('''
        SELECT * FROM versions 
        WHERE version_type = ? AND is_approved = 1 
        ORDER BY created_at DESC LIMIT 1
    ''', (version_type,)) as cursor:
        row = await cursor.fetchone()
    
    if row:
        d = dict(row)
        d['is_approved'] = bool(d.get('is_approved', 0))
        d['is_testing'] = bool(d.get('is_testing', 0))
        return d
    return None

async def get_version(version: str, version_type: str = "client") -> Optional[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('''
        SELECT * FROM versions WHERE version = ? AND version_type = ?
    ''', (version, version_type)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None

async def add_version(version: str, version_type: str, file_path: str = None, 
                     file_hash: str = None, changelog: str = "", 
                     is_approved: bool = False, is_testing: bool = False,
                     created_by: int = None) -> bool:
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            INSERT INTO versions (version, version_type, file_path, file_hash, 
                                changelog, is_approved, is_testing, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (version) DO UPDATE SET
                file_path = COALESCE(?, versions.file_path),
                file_hash = COALESCE(?, versions.file_hash),
                changelog = COALESCE(?, versions.changelog),
                is_approved = ?,
                is_testing = ?
        ''', (version, version_type, file_path, file_hash, changelog, 
              1 if is_approved else 0, 1 if is_testing else 0, created_by,
              file_path, file_hash, changelog, 1 if is_approved else 0, 1 if is_testing else 0))
        await conn.commit()
        return True
    except Exception as e:
        print(f"Error adding version: {e}")
        return False

async def approve_version(version: str, version_type: str = "client") -> bool:
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            UPDATE versions SET is_approved = 1 
            WHERE version = ? AND version_type = ?
        ''', (version, version_type))
        await conn.commit()
        return True
    except:
        return False

async def get_available_updates(pc_id: str, current_version: str, version_type: str = "client") -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    
    pc = await get_pc(pc_id)
    is_test = pc.get('is_test_pc', False) if pc else False
    
    query = '''
        SELECT * FROM versions 
        WHERE version_type = ? 
        AND (is_approved = 1 OR is_testing = ?)
        AND version > ?
        ORDER BY created_at DESC
    '''
    params = (version_type, 1 if is_test else 0, current_version)
    
    if not is_test:
        query = '''
             SELECT * FROM versions 
             WHERE version_type = ? 
             AND is_approved = 1
             AND version > ?
             ORDER BY created_at DESC
        '''
        params = (version_type, current_version)
        
    async with conn.execute(query, params) as cursor:
        rows = await cursor.fetchall()
        
    return [dict(row) for row in rows]

async def set_pc_version(pc_id: str, version: str, version_type: str = "client") -> bool:
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            UPDATE pc_versions SET is_current = 0 
            WHERE pc_id = ? AND version_type = ?
        ''', (pc_id, version_type))
        
        await conn.execute('''
            INSERT INTO pc_versions (pc_id, version, version_type, installed_at, is_current)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP, 1)
            ON CONFLICT (pc_id, version, version_type) DO UPDATE SET
                is_current = 1,
                installed_at = CURRENT_TIMESTAMP
        ''', (pc_id, version, version_type))
        
        await conn.execute('''
            UPDATE pcs SET current_version = ?, last_update_check = CURRENT_TIMESTAMP
            WHERE pc_id = ?
        ''', (version, pc_id))
        await conn.commit()
        return True
    except:
        return False

# Module Functions
async def get_all_modules() -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM modules ORDER BY module_name') as cursor:
        rows = await cursor.fetchall()
    return [dict(row) for row in rows]

async def get_module(module_id: int) -> Optional[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('SELECT * FROM modules WHERE id = ?', (module_id,)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None

async def add_module(module_name: str, module_type: str, github_path: str = None,
                    version: str = None, file_path: str = None, file_hash: str = None,
                    is_compiled: bool = False, description: str = "") -> int:
    db = await get_db()
    conn = db.get_conn()
    compiled_val = 1 if is_compiled else 0
    
    cursor = await conn.execute('''
        INSERT INTO modules (module_name, module_type, github_path, version, 
                           file_path, file_hash, is_compiled, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (module_name) DO UPDATE SET
            module_type = ?,
            github_path = COALESCE(?, modules.github_path),
            version = COALESCE(?, modules.version),
            file_path = COALESCE(?, modules.file_path),
            file_hash = COALESCE(?, modules.file_hash),
            is_compiled = ?,
            description = COALESCE(?, modules.description),
            updated_at = CURRENT_TIMESTAMP
    ''', (module_name, module_type, github_path, version, file_path, file_hash, compiled_val, description,
          module_type, github_path, version, file_path, file_hash, compiled_val, description))
    await conn.commit()
    return cursor.lastrowid

async def get_pc_modules(pc_id: str) -> List[Dict]:
    db = await get_db()
    conn = db.get_conn()
    async with conn.execute('''
        SELECT m.*, pm.is_installed, pm.installed_version, pm.installed_at
        FROM modules m
        LEFT JOIN pc_modules pm ON m.id = pm.module_id AND pm.pc_id = ?
        ORDER BY m.module_name
    ''', (pc_id,)) as cursor:
        rows = await cursor.fetchall()
    return [dict(row) for row in rows]

async def install_module_on_pc(pc_id: str, module_id: int, version: str) -> bool:
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            INSERT INTO pc_modules (pc_id, module_id, is_installed, 
                                   installed_version, installed_at)
            VALUES (?, ?, 1, ?, CURRENT_TIMESTAMP)
            ON CONFLICT (pc_id, module_id) DO UPDATE SET
                is_installed = 1,
                installed_version = ?,
                installed_at = CURRENT_TIMESTAMP
        ''', (pc_id, module_id, version, version))
        await conn.commit()
        return True
    except:
        return False

async def uninstall_module_from_pc(pc_id: str, module_id: int) -> bool:
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            UPDATE pc_modules SET is_installed = 0 
            WHERE pc_id = ? AND module_id = ?
        ''', (pc_id, module_id))
        await conn.commit()
        return True
    except:
        return False

# ============== Dashboard Users ==============

async def get_all_dashboard_users() -> List[Dict[str, Any]]:
    """Get all dashboard users for authentication"""
    db = await get_db()
    conn = db.get_conn()
    cursor = await conn.execute('SELECT * FROM dashboard_users')
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]

async def get_dashboard_user(username: str) -> Optional[Dict[str, Any]]:
    """Get a specific dashboard user by username"""
    db = await get_db()
    conn = db.get_conn()
    cursor = await conn.execute('SELECT * FROM dashboard_users WHERE username = ?', (username,))
    row = await cursor.fetchone()
    return dict(row) if row else None

async def add_dashboard_user(username: str, password_hash: str, auth_key: str, created_by: int = None) -> bool:
    """Add a new dashboard user"""
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('''
            INSERT INTO dashboard_users (username, password, auth_key, created_by)
            VALUES (?, ?, ?, ?)
        ''', (username, password_hash, auth_key, created_by))
        await conn.commit()
        return True
    except:
        return False

async def delete_dashboard_user(username: str) -> bool:
    """Delete a dashboard user"""
    db = await get_db()
    conn = db.get_conn()
    try:
        await conn.execute('DELETE FROM dashboard_users WHERE username = ?', (username,))
        await conn.commit()
        return True
    except:
        return False

