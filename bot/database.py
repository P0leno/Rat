import asyncio
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
import asyncpg
from .config import (
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD,
    DB_POOL_MIN, DB_POOL_MAX,
    CACHE_TTL_PC_STATUS, CACHE_TTL_PC_INFO, CACHE_TTL_ADMIN, 
    CACHE_TTL_SETTINGS, CACHE_TTL_USER
)
from .cache import get_cache, RedisCache


class Database:
    _pool: Optional[asyncpg.Pool] = None
    _cache: Optional[RedisCache] = None
    _lock = asyncio.Lock()

    @classmethod
    async def init(cls) -> 'Database':
        async with cls._lock:
            if cls._pool is None:
                cls._pool = await asyncpg.create_pool(
                    host=DB_HOST,
                    port=DB_PORT,
                    database=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    min_size=DB_POOL_MIN,
                    max_size=DB_POOL_MAX,
                    command_timeout=30,
                    max_inactive_connection_lifetime=300,
                    statement_cache_size=100
                )
            if cls._cache is None:
                cls._cache = await get_cache()
        return cls()

    @classmethod
    async def close(cls):
        if cls._pool:
            await cls._pool.close()
            cls._pool = None

    @classmethod
    def get_pool(cls) -> asyncpg.Pool:
        if cls._pool is None:
            raise RuntimeError("Database not initialized. Call Database.init() first.")
        return cls._pool

    @classmethod
    def get_cache(cls) -> RedisCache:
        if cls._cache is None:
            raise RuntimeError("Cache not initialized. Call Database.init() first.")
        return cls._cache


_db: Optional[Database] = None


async def get_db() -> Database:
    global _db
    if _db is None:
        _db = await Database.init()
    return _db


async def init_db():
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username VARCHAR(255),
                first_name VARCHAR(255),
                last_name VARCHAR(255),
                registered_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                user_id BIGINT PRIMARY KEY,
                username VARCHAR(255),
                added_by BIGINT,
                added_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS pcs (
                pc_id VARCHAR(255) PRIMARY KEY,
                ip_address VARCHAR(45),
                name VARCHAR(255),
                os_info TEXT,
                cpu_info TEXT,
                gpu_info TEXT,
                ram_total TEXT,
                disks_info TEXT,
                devices_info TEXT,
                is_online BOOLEAN DEFAULT FALSE,
                last_online TIMESTAMPTZ,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS logs (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT,
                pc_id VARCHAR(255),
                action VARCHAR(255),
                details TEXT,
                timestamp TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key VARCHAR(255) PRIMARY KEY,
                value TEXT
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS dashboard_users (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(255) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                auth_key VARCHAR(255) NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                created_by BIGINT
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS versions (
                id BIGSERIAL PRIMARY KEY,
                version VARCHAR(50) UNIQUE NOT NULL,
                version_type VARCHAR(20) NOT NULL DEFAULT 'client',
                file_path TEXT,
                file_hash VARCHAR(64),
                changelog TEXT,
                is_approved BOOLEAN DEFAULT FALSE,
                is_testing BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                created_by BIGINT
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS pc_versions (
                pc_id VARCHAR(255) NOT NULL,
                version VARCHAR(50) NOT NULL,
                version_type VARCHAR(20) NOT NULL DEFAULT 'client',
                installed_at TIMESTAMPTZ DEFAULT NOW(),
                is_current BOOLEAN DEFAULT TRUE,
                PRIMARY KEY (pc_id, version, version_type)
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS modules (
                id BIGSERIAL PRIMARY KEY,
                module_name VARCHAR(255) UNIQUE NOT NULL,
                module_type VARCHAR(50) NOT NULL,
                github_path TEXT,
                version VARCHAR(50),
                file_path TEXT,
                file_hash VARCHAR(64),
                is_compiled BOOLEAN DEFAULT FALSE,
                is_active BOOLEAN DEFAULT TRUE,
                description TEXT,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS pc_modules (
                pc_id VARCHAR(255) NOT NULL,
                module_id BIGINT NOT NULL,
                is_installed BOOLEAN DEFAULT FALSE,
                installed_version VARCHAR(50),
                installed_at TIMESTAMPTZ,
                PRIMARY KEY (pc_id, module_id),
                FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS update_rollbacks (
                id BIGSERIAL PRIMARY KEY,
                pc_id VARCHAR(255) NOT NULL,
                from_version VARCHAR(50) NOT NULL,
                to_version VARCHAR(50) NOT NULL,
                version_type VARCHAR(20) NOT NULL,
                rollback_reason TEXT,
                rollback_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            ALTER TABLE pcs ADD COLUMN IF NOT EXISTS is_test_pc BOOLEAN DEFAULT FALSE,
                           ADD COLUMN IF NOT EXISTS current_version VARCHAR(50),
                           ADD COLUMN IF NOT EXISTS last_update_check TIMESTAMPTZ
        ''')
        
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_users_registered ON users(registered_at)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_online ON pcs(is_online)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_last_online ON pcs(last_online DESC)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp DESC)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_pc_id ON logs(pc_id)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_user_id ON logs(user_id)')


async def add_admin(user_id: int, username: str, added_by: int = None):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO admins (user_id, username, added_by, added_at)
            VALUES ($1, $2, $3, NOW())
            ON CONFLICT (user_id) DO UPDATE SET username = $2, added_by = $3
        ''', user_id, username, added_by)
    
    await cache.set(f"admin:{user_id}", "1", CACHE_TTL_ADMIN)
    await cache.delete("admins:all")


async def remove_admin(user_id: int):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('DELETE FROM admins WHERE user_id = $1', user_id)
    
    await cache.delete(f"admin:{user_id}")
    await cache.delete("admins:all")


async def is_admin(user_id: int) -> bool:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"admin:{user_id}")
    if cached is not None:
        return cached == "1"
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT user_id FROM admins WHERE user_id = $1', user_id)
    
    is_adm = row is not None
    await cache.set(f"admin:{user_id}", "1" if is_adm else "0", CACHE_TTL_ADMIN)
    return is_adm


async def get_all_admins() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("admins:all")
    if cached is not None:
        return cached
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM admins ORDER BY added_at DESC')
    
    result = [dict(row) for row in rows]
    await cache.set_json("admins:all", result, CACHE_TTL_ADMIN)
    return result


async def log_user(user_id: int, username: str, first_name: str, last_name: str):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO users (user_id, username, first_name, last_name, registered_at)
            VALUES ($1, $2, $3, $4, NOW())
            ON CONFLICT (user_id) DO UPDATE SET 
                username = COALESCE($2, users.username),
                first_name = COALESCE($3, users.first_name),
                last_name = COALESCE($4, users.last_name)
        ''', user_id, username, first_name, last_name)
    
    await cache.delete("users:all")


async def get_all_users() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("users:all")
    if cached is not None:
        return cached
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM users ORDER BY registered_at ASC')
    
    result = [dict(row) for row in rows]
    await cache.set_json("users:all", result, CACHE_TTL_USER)
    return result


async def add_pc(pc_id: str, ip_address: str, pc_info: dict):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO pcs (pc_id, ip_address, name, os_info, cpu_info, gpu_info, 
                           ram_total, disks_info, devices_info, is_online, last_online, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, TRUE, NOW(), NOW())
            ON CONFLICT (pc_id) DO UPDATE SET
                ip_address = $2,
                name = COALESCE($3, pcs.name),
                os_info = COALESCE($4, pcs.os_info),
                cpu_info = COALESCE($5, pcs.cpu_info),
                gpu_info = COALESCE($6, pcs.gpu_info),
                ram_total = COALESCE($7, pcs.ram_total),
                disks_info = COALESCE($8, pcs.disks_info),
                devices_info = COALESCE($9, pcs.devices_info),
                is_online = TRUE,
                last_online = NOW()
        ''',
            pc_id,
            ip_address,
            pc_info.get('name', ip_address),
            pc_info.get('os_info', ''),
            pc_info.get('cpu_info', ''),
            pc_info.get('gpu_info', ''),
            pc_info.get('ram_total', ''),
            pc_info.get('disks_info', ''),
            pc_info.get('devices_info', '')
        )
    
    pc_data = {
        'pc_id': pc_id,
        'ip_address': ip_address,
        'name': pc_info.get('name', ip_address),
        'os_info': pc_info.get('os_info', ''),
        'cpu_info': pc_info.get('cpu_info', ''),
        'gpu_info': pc_info.get('gpu_info', ''),
        'ram_total': pc_info.get('ram_total', ''),
        'disks_info': pc_info.get('disks_info', ''),
        'devices_info': pc_info.get('devices_info', ''),
        'is_online': True
    }
    await cache.set_json(f"pc:{pc_id}", pc_data, CACHE_TTL_PC_INFO)
    await cache.set(f"pc:status:{pc_id}", "1", CACHE_TTL_PC_STATUS)
    await cache.delete("pcs:all")


async def update_pc_status(pc_id: str, is_online: bool):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            UPDATE pcs SET is_online = $1, last_online = NOW() WHERE pc_id = $2
        ''', is_online, pc_id)
    
    await cache.set(f"pc:status:{pc_id}", "1" if is_online else "0", CACHE_TTL_PC_STATUS)
    await cache.delete(f"pc:{pc_id}")
    await cache.delete("pcs:all")


async def get_all_pcs() -> List[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("pcs:all")
    if cached is not None:
        return cached
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM pcs ORDER BY last_online DESC NULLS LAST')
    
    result = [dict(row) for row in rows]
    await cache.set_json("pcs:all", result, CACHE_TTL_PC_INFO)
    return result


async def get_pc(pc_id: str) -> Optional[Dict]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json(f"pc:{pc_id}")
    if cached is not None:
        return cached
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM pcs WHERE pc_id = $1', pc_id)
    
    if row is None:
        return None
    
    result = dict(row)
    await cache.set_json(f"pc:{pc_id}", result, CACHE_TTL_PC_INFO)
    return result


async def rename_pc(pc_id: str, new_name: str):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('UPDATE pcs SET name = $1 WHERE pc_id = $2', new_name, pc_id)
    
    await cache.delete(f"pc:{pc_id}")
    await cache.delete("pcs:all")


async def delete_pc(pc_id: str):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('DELETE FROM pcs WHERE pc_id = $1', pc_id)
        await conn.execute('DELETE FROM logs WHERE pc_id = $1', pc_id)
    
    await cache.delete(f"pc:{pc_id}")
    await cache.delete(f"pc:status:{pc_id}")
    await cache.delete("pcs:all")


async def pc_exists(pc_id: str) -> bool:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"pc:exists:{pc_id}")
    if cached is not None:
        return cached == "1"
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT pc_id FROM pcs WHERE pc_id = $1', pc_id)
    
    exists = row is not None
    await cache.set(f"pc:exists:{pc_id}", "1" if exists else "0", CACHE_TTL_PC_INFO)
    return exists


async def add_log(user_id: int, pc_id: str, action: str, details: str = ""):
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO logs (user_id, pc_id, action, details, timestamp)
            VALUES ($1, $2, $3, $4, NOW())
        ''', user_id, pc_id, action, details)


async def add_logs_batch(logs: List[tuple]):
    if not logs:
        return
    
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.executemany('''
            INSERT INTO logs (user_id, pc_id, action, details, timestamp)
            VALUES ($1, $2, $3, $4, NOW())
        ''', logs)


async def get_logs(limit: int = 100) -> List[Dict]:
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT * FROM logs ORDER BY timestamp DESC LIMIT $1', limit
        )
    
    return [dict(row) for row in rows]


async def get_logs_by_pc(pc_id: str, limit: int = 50) -> List[Dict]:
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT * FROM logs WHERE pc_id = $1 ORDER BY timestamp DESC LIMIT $2',
            pc_id, limit
        )
    
    return [dict(row) for row in rows]


async def get_logs_by_user(user_id: int, limit: int = 50) -> List[Dict]:
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            'SELECT * FROM logs WHERE user_id = $1 ORDER BY timestamp DESC LIMIT $2',
            user_id, limit
        )
    
    return [dict(row) for row in rows]


async def get_setting(key: str, default=None) -> Optional[str]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get(f"setting:{key}")
    if cached is not None:
        return cached if cached != "__NULL__" else default
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT value FROM settings WHERE key = $1', key)
    
    if row is None:
        await cache.set(f"setting:{key}", "__NULL__", CACHE_TTL_SETTINGS)
        return default
    
    value = row['value']
    await cache.set(f"setting:{key}", value, CACHE_TTL_SETTINGS)
    return value


async def set_setting(key: str, value: str):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO settings (key, value) VALUES ($1, $2)
            ON CONFLICT (key) DO UPDATE SET value = $2
        ''', key, value)
    
    await cache.set(f"setting:{key}", value, CACHE_TTL_SETTINGS)


async def delete_setting(key: str):
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('DELETE FROM settings WHERE key = $1', key)
    
    await cache.delete(f"setting:{key}")


async def get_stats() -> Dict[str, Any]:
    db = await get_db()
    cache = db.get_cache()
    
    cached = await cache.get_json("stats:global")
    if cached is not None:
        return cached
    
    pool = db.get_pool()
    async with pool.acquire() as conn:
        users_count = await conn.fetchval('SELECT COUNT(*) FROM users')
        admins_count = await conn.fetchval('SELECT COUNT(*) FROM admins')
        pcs_count = await conn.fetchval('SELECT COUNT(*) FROM pcs')
        pcs_online = await conn.fetchval('SELECT COUNT(*) FROM pcs WHERE is_online = TRUE')
        logs_count = await conn.fetchval('SELECT COUNT(*) FROM logs')
    
    stats = {
        'users': users_count,
        'admins': admins_count,
        'pcs_total': pcs_count,
        'pcs_online': pcs_online,
        'logs': logs_count
    }
    
    await cache.set_json("stats:global", stats, 60)
    return stats


async def cleanup_old_logs(days: int = 30):
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            DELETE FROM logs WHERE timestamp < NOW() - INTERVAL '%s days'
        ''' % days)


async def vacuum_db():
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('VACUUM ANALYZE')


async def export_db() -> bytes:
    db = await get_db()
    pool = db.get_pool()
    
    export_data = {
        'users': [],
        'admins': [],
        'pcs': [],
        'logs': [],
        'settings': []
    }
    
    async with pool.acquire() as conn:
        for table in export_data.keys():
            rows = await conn.fetch(f'SELECT * FROM {table}')
            export_data[table] = [dict(row) for row in rows]
    
    def json_serializer(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
    
    return json.dumps(export_data, default=json_serializer, indent=2).encode('utf-8')


async def clear_cache():
    db = await get_db()
    cache = db.get_cache()
    
    await cache.delete_pattern("admin:*")
    await cache.delete_pattern("pc:*")
    await cache.delete_pattern("user:*")
    await cache.delete_pattern("setting:*")
    await cache.delete_pattern("stats:*")
    await cache.delete("admins:all")
    await cache.delete("users:all")
    await cache.delete("pcs:all")


async def add_dashboard_user(username: str, password_hash: str, auth_key: str, created_by: int):
    """Adds a new dashboard user."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO dashboard_users (username, password, auth_key, created_by, created_at)
            VALUES ($1, $2, $3, $4, NOW())
        ''', username, password_hash, auth_key, created_by)


async def delete_dashboard_user(username: str):
    """Deletes a dashboard user by username."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('DELETE FROM dashboard_users WHERE username = $1', username)


async def get_all_dashboard_users() -> List[Dict]:
    """Returns all dashboard users."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM dashboard_users ORDER BY created_at DESC')
    
    return [dict(row) for row in rows]


async def get_dashboard_user_by_username(username: str) -> Optional[Dict]:
    """Returns a dashboard user by username."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM dashboard_users WHERE username = $1', username)
    
    return dict(row) if row else None


# Version Management Functions
async def get_current_version(version_type: str = "client") -> Optional[Dict]:
    """Get current approved version for client or bot."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT * FROM versions 
            WHERE version_type = $1 AND is_approved = TRUE 
            ORDER BY created_at DESC LIMIT 1
        ''', version_type)
    
    return dict(row) if row else None


async def get_version(version: str, version_type: str = "client") -> Optional[Dict]:
    """Get specific version."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT * FROM versions 
            WHERE version = $1 AND version_type = $2
        ''', version, version_type)
    
    return dict(row) if row else None


async def add_version(version: str, version_type: str, file_path: str = None, 
                     file_hash: str = None, changelog: str = "", 
                     is_approved: bool = False, is_testing: bool = False,
                     created_by: int = None) -> bool:
    """Add new version."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO versions (version, version_type, file_path, file_hash, 
                                    changelog, is_approved, is_testing, created_by)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (version) DO UPDATE SET
                    file_path = COALESCE($3, versions.file_path),
                    file_hash = COALESCE($4, versions.file_hash),
                    changelog = COALESCE($5, versions.changelog),
                    is_approved = $6,
                    is_testing = $7
            ''', version, version_type, file_path, file_hash, changelog, 
                is_approved, is_testing, created_by)
        return True
    except Exception as e:
        print(f"Error adding version: {e}")
        return False


async def approve_version(version: str, version_type: str = "client") -> bool:
    """Approve version for distribution."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                UPDATE versions SET is_approved = TRUE 
                WHERE version = $1 AND version_type = $2
            ''', version, version_type)
        return True
    except:
        return False


async def get_available_updates(pc_id: str, current_version: str, version_type: str = "client") -> List[Dict]:
    """Get available updates for PC (approved or testing if PC is test)."""
    db = await get_db()
    pool = db.get_pool()
    
    # Check if PC is test PC
    pc = await get_pc(pc_id)
    is_test = pc.get('is_test_pc', False) if pc else False
    
    async with pool.acquire() as conn:
        if is_test:
            # Test PCs get all updates (approved and testing)
            rows = await conn.fetch('''
                SELECT * FROM versions 
                WHERE version_type = $1 
                AND (is_approved = TRUE OR is_testing = TRUE)
                AND version > $2
                ORDER BY created_at DESC
            ''', version_type, current_version)
        else:
            # Regular PCs only get approved updates
            rows = await conn.fetch('''
                SELECT * FROM versions 
                WHERE version_type = $1 
                AND is_approved = TRUE
                AND version > $2
                ORDER BY created_at DESC
            ''', version_type, current_version)
    
    return [dict(row) for row in rows]


async def set_pc_version(pc_id: str, version: str, version_type: str = "client") -> bool:
    """Set current version for PC."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            # Mark all versions as not current
            await conn.execute('''
                UPDATE pc_versions SET is_current = FALSE 
                WHERE pc_id = $1 AND version_type = $2
            ''', pc_id, version_type)
            
            # Add new version record
            await conn.execute('''
                INSERT INTO pc_versions (pc_id, version, version_type, installed_at, is_current)
                VALUES ($1, $2, $3, NOW(), TRUE)
                ON CONFLICT (pc_id, version, version_type) DO UPDATE SET
                    is_current = TRUE,
                    installed_at = NOW()
            ''', pc_id, version, version_type)
            
            # Update PC table
            await conn.execute('''
                UPDATE pcs SET current_version = $1, last_update_check = NOW()
                WHERE pc_id = $2
            ''', version, pc_id)
        
        return True
    except:
        return False


async def set_pc_test_mode(pc_id: str, is_test: bool) -> bool:
    """Set PC as test PC."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                UPDATE pcs SET is_test_pc = $1 WHERE pc_id = $2
            ''', is_test, pc_id)
        return True
    except:
        return False


async def add_rollback(pc_id: str, from_version: str, to_version: str, 
                      version_type: str, reason: str = "") -> bool:
    """Record version rollback."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO update_rollbacks (pc_id, from_version, to_version, 
                                             version_type, rollback_reason)
                VALUES ($1, $2, $3, $4, $5)
            ''', pc_id, from_version, to_version, version_type, reason)
        return True
    except:
        return False


# Module Management Functions
async def get_all_modules() -> List[Dict]:
    """Get all modules."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM modules ORDER BY module_name')
    
    return [dict(row) for row in rows]


async def get_module(module_id: int) -> Optional[Dict]:
    """Get module by ID."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM modules WHERE id = $1', module_id)
    
    return dict(row) if row else None


async def add_module(module_name: str, module_type: str, github_path: str = None,
                    version: str = None, file_path: str = None, file_hash: str = None,
                    is_compiled: bool = False, description: str = "") -> int:
    """Add new module."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            INSERT INTO modules (module_name, module_type, github_path, version, 
                               file_path, file_hash, is_compiled, description)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (module_name) DO UPDATE SET
                module_type = $2,
                github_path = COALESCE($3, modules.github_path),
                version = COALESCE($4, modules.version),
                file_path = COALESCE($5, modules.file_path),
                file_hash = COALESCE($6, modules.file_hash),
                is_compiled = $7,
                description = COALESCE($8, modules.description),
                updated_at = NOW()
            RETURNING id
        ''', module_name, module_type, github_path, version, file_path, 
            file_hash, is_compiled, description)
    
    return row['id'] if row else None


async def get_pc_modules(pc_id: str) -> List[Dict]:
    """Get installed modules for PC."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch('''
            SELECT m.*, pm.is_installed, pm.installed_version, pm.installed_at
            FROM modules m
            LEFT JOIN pc_modules pm ON m.id = pm.module_id AND pm.pc_id = $1
            ORDER BY m.module_name
        ''', pc_id)
    
    return [dict(row) for row in rows]


async def install_module_on_pc(pc_id: str, module_id: int, version: str) -> bool:
    """Install module on PC."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                INSERT INTO pc_modules (pc_id, module_id, is_installed, 
                                       installed_version, installed_at)
                VALUES ($1, $2, TRUE, $3, NOW())
                ON CONFLICT (pc_id, module_id) DO UPDATE SET
                    is_installed = TRUE,
                    installed_version = $3,
                    installed_at = NOW()
            ''', pc_id, module_id, version)
        return True
    except:
        return False


async def uninstall_module_from_pc(pc_id: str, module_id: int) -> bool:
    """Uninstall module from PC."""
    db = await get_db()
    pool = db.get_pool()
    
    try:
        async with pool.acquire() as conn:
            await conn.execute('''
                UPDATE pc_modules SET is_installed = FALSE 
                WHERE pc_id = $1 AND module_id = $2
            ''', pc_id, module_id)
        return True
    except:
        return False


# Version Management Functions
async def get_current_version(version_type: str = "client") -> Optional[str]:
    """Get current approved version from database."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            'SELECT version FROM versions WHERE version_type = $1 AND is_approved = TRUE ORDER BY created_at DESC LIMIT 1',
            version_type
        )
    
    return row['version'] if row else None


async def add_version(version: str, version_type: str, file_path: str = None, file_hash: str = None,
                     changelog: str = "", is_approved: bool = False, is_testing: bool = False, created_by: int = None):
    """Add a new version."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO versions (version, version_type, file_path, file_hash, changelog, is_approved, is_testing, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (version) DO UPDATE SET
                file_path = COALESCE($3, versions.file_path),
                file_hash = COALESCE($4, versions.file_hash),
                changelog = COALESCE($5, versions.changelog),
                is_approved = $6,
                is_testing = $7
        ''', version, version_type, file_path, file_hash, changelog, is_approved, is_testing, created_by)


async def approve_version(version: str, version_type: str):
    """Approve a version for deployment."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute(
            'UPDATE versions SET is_approved = TRUE WHERE version = $1 AND version_type = $2',
            version, version_type
        )


async def get_pending_updates(pc_id: str) -> List[Dict]:
    """Get pending updates for a PC."""
    db = await get_db()
    pool = db.get_pool()
    
    pc = await get_pc(pc_id)
    if not pc:
        return []
    
    is_test = pc.get('is_test_pc', False)
    current_version = pc.get('current_version')
    
    async with pool.acquire() as conn:
        if is_test:
            # Test PCs get all versions
            rows = await conn.fetch('''
                SELECT * FROM versions 
                WHERE version_type = 'client' 
                AND (version != $1 OR $1 IS NULL)
                ORDER BY created_at DESC
            ''', current_version)
        else:
            # Regular PCs only get approved versions
            rows = await conn.fetch('''
                SELECT * FROM versions 
                WHERE version_type = 'client' 
                AND is_approved = TRUE 
                AND (version != $1 OR $1 IS NULL)
                ORDER BY created_at DESC
            ''', current_version)
    
    return [dict(row) for row in rows]


async def set_pc_version(pc_id: str, version: str, version_type: str = "client"):
    """Set PC version and mark previous as not current."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        # Mark all previous versions as not current
        await conn.execute('''
            UPDATE pc_versions SET is_current = FALSE 
            WHERE pc_id = $1 AND version_type = $2
        ''', pc_id, version_type)
        
        # Add new version record
        await conn.execute('''
            INSERT INTO pc_versions (pc_id, version, version_type, is_current)
            VALUES ($1, $2, $3, TRUE)
            ON CONFLICT (pc_id, version, version_type) DO UPDATE SET is_current = TRUE, installed_at = NOW()
        ''', pc_id, version, version_type)
        
        # Update PC table
        await conn.execute('''
            UPDATE pcs SET current_version = $1, last_update_check = NOW() WHERE pc_id = $2
        ''', version, pc_id)


async def get_pc_previous_version(pc_id: str, version_type: str = "client") -> Optional[str]:
    """Get previous version for rollback."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT version FROM pc_versions 
            WHERE pc_id = $1 AND version_type = $2 AND is_current = FALSE 
            ORDER BY installed_at DESC LIMIT 1
        ''', pc_id, version_type)
    
    return row['version'] if row else None


async def rollback_pc_version(pc_id: str, from_version: str, to_version: str, version_type: str, reason: str):
    """Rollback PC to previous version."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        # Log rollback
        await conn.execute('''
            INSERT INTO update_rollbacks (pc_id, from_version, to_version, version_type, rollback_reason)
            VALUES ($1, $2, $3, $4, $5)
        ''', pc_id, from_version, to_version, version_type, reason)
        
        # Set previous version as current
        await set_pc_version(pc_id, to_version, version_type)


async def set_test_pc(pc_id: str, is_test: bool):
    """Mark PC as test PC."""
    db = await get_db()
    pool = db.get_pool()
    cache = db.get_cache()
    
    async with pool.acquire() as conn:
        await conn.execute('UPDATE pcs SET is_test_pc = $1 WHERE pc_id = $2', is_test, pc_id)
    
    await cache.delete(f"pc:{pc_id}")
    await cache.delete("pcs:all")


# Module Management Functions
async def add_module(module_name: str, module_type: str, github_path: str = None, version: str = None,
                    file_path: str = None, file_hash: str = None, is_compiled: bool = False,
                    description: str = ""):
    """Add a new module."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO modules (module_name, module_type, github_path, version, file_path, file_hash, is_compiled, description)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (module_name) DO UPDATE SET
                module_type = $2,
                github_path = COALESCE($3, modules.github_path),
                version = COALESCE($4, modules.version),
                file_path = COALESCE($5, modules.file_path),
                file_hash = COALESCE($6, modules.file_hash),
                is_compiled = $7,
                description = COALESCE($8, modules.description),
                updated_at = NOW()
        ''', module_name, module_type, github_path, version, file_path, file_hash, is_compiled, description)


async def get_all_modules() -> List[Dict]:
    """Get all modules."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM modules ORDER BY created_at DESC')
    
    return [dict(row) for row in rows]


async def get_module(module_id: int) -> Optional[Dict]:
    """Get module by ID."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM modules WHERE id = $1', module_id)
    
    return dict(row) if row else None


async def install_module_on_pc(pc_id: str, module_id: int, version: str = None):
    """Install module on PC."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO pc_modules (pc_id, module_id, is_installed, installed_version, installed_at)
            VALUES ($1, $2, TRUE, $3, NOW())
            ON CONFLICT (pc_id, module_id) DO UPDATE SET
                is_installed = TRUE,
                installed_version = COALESCE($3, pc_modules.installed_version),
                installed_at = NOW()
        ''', pc_id, module_id, version)


async def uninstall_module_from_pc(pc_id: str, module_id: int):
    """Uninstall module from PC."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        await conn.execute('''
            UPDATE pc_modules SET is_installed = FALSE WHERE pc_id = $1 AND module_id = $2
        ''', pc_id, module_id)


async def get_pc_modules(pc_id: str) -> List[Dict]:
    """Get modules installed on PC."""
    db = await get_db()
    pool = db.get_pool()
    
    async with pool.acquire() as conn:
        rows = await conn.fetch('''
            SELECT m.*, pm.is_installed, pm.installed_version, pm.installed_at
            FROM modules m
            LEFT JOIN pc_modules pm ON m.id = pm.module_id AND pm.pc_id = $1
            WHERE pm.is_installed = TRUE OR pm.pc_id IS NULL
            ORDER BY m.module_name
        ''', pc_id)
    
    return [dict(row) for row in rows]
