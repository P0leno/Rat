#!/usr/bin/env python3
"""
Migration script to transfer data from SQLite to PostgreSQL.
Run this after setting up PostgreSQL and before starting the bot with the new database.

Usage:
    python migrate_to_postgres.py
"""

import asyncio
import aiosqlite
import asyncpg
from datetime import datetime
from config import (
    DB_PATH, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
)


async def migrate():
    print("=" * 50)
    print("SQLite to PostgreSQL Migration")
    print("=" * 50)
    
    try:
        sqlite_conn = await aiosqlite.connect(DB_PATH)
        sqlite_conn.row_factory = aiosqlite.Row
        print(f"✅ Connected to SQLite: {DB_PATH}")
    except Exception as e:
        print(f"❌ Failed to connect to SQLite: {e}")
        return False
    
    try:
        pg_conn = await asyncpg.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        print(f"✅ Connected to PostgreSQL: {DB_HOST}:{DB_PORT}/{DB_NAME}")
    except Exception as e:
        print(f"❌ Failed to connect to PostgreSQL: {e}")
        print("\nMake sure PostgreSQL is running and the database exists:")
        print(f"  createdb -U {DB_USER} {DB_NAME}")
        await sqlite_conn.close()
        return False
    
    try:
        await pg_conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username VARCHAR(255),
                first_name VARCHAR(255),
                last_name VARCHAR(255),
                registered_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await pg_conn.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                user_id BIGINT PRIMARY KEY,
                username VARCHAR(255),
                added_by BIGINT,
                added_at TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await pg_conn.execute('''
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
        
        await pg_conn.execute('''
            CREATE TABLE IF NOT EXISTS logs (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT,
                pc_id VARCHAR(255),
                action VARCHAR(255),
                details TEXT,
                timestamp TIMESTAMPTZ DEFAULT NOW()
            )
        ''')
        
        await pg_conn.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key VARCHAR(255) PRIMARY KEY,
                value TEXT
            )
        ''')
        
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_users_registered ON users(registered_at)')
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_online ON pcs(is_online)')
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_pcs_last_online ON pcs(last_online DESC)')
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp DESC)')
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_pc_id ON logs(pc_id)')
        await pg_conn.execute('CREATE INDEX IF NOT EXISTS idx_logs_user_id ON logs(user_id)')
        
        print("✅ PostgreSQL tables created")
    except Exception as e:
        print(f"❌ Failed to create tables: {e}")
        await sqlite_conn.close()
        await pg_conn.close()
        return False
    
    def parse_datetime(dt_str):
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(dt_str.replace(' ', 'T'))
        except:
            try:
                return datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S.%f')
            except:
                try:
                    return datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
                except:
                    return None
    
    print("\nMigrating users...")
    try:
        cursor = await sqlite_conn.execute('SELECT * FROM users')
        rows = await cursor.fetchall()
        count = 0
        for row in rows:
            try:
                await pg_conn.execute('''
                    INSERT INTO users (user_id, username, first_name, last_name, registered_at)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (user_id) DO NOTHING
                ''', row[0], row[1], row[2], row[3], parse_datetime(row[4]))
                count += 1
            except Exception as e:
                print(f"  ⚠️ Failed to migrate user {row[0]}: {e}")
        print(f"  ✅ Migrated {count} users")
    except Exception as e:
        print(f"  ⚠️ No users table or error: {e}")
    
    print("Migrating admins...")
    try:
        cursor = await sqlite_conn.execute('SELECT * FROM admins')
        rows = await cursor.fetchall()
        count = 0
        for row in rows:
            try:
                await pg_conn.execute('''
                    INSERT INTO admins (user_id, username, added_by, added_at)
                    VALUES ($1, $2, $3, $4)
                    ON CONFLICT (user_id) DO NOTHING
                ''', row[0], row[1], row[2], parse_datetime(row[3]) if len(row) > 3 else None)
                count += 1
            except Exception as e:
                print(f"  ⚠️ Failed to migrate admin {row[0]}: {e}")
        print(f"  ✅ Migrated {count} admins")
    except Exception as e:
        print(f"  ⚠️ No admins table or error: {e}")
    
    print("Migrating PCs...")
    try:
        cursor = await sqlite_conn.execute('SELECT * FROM pcs')
        rows = await cursor.fetchall()
        count = 0
        for row in rows:
            try:
                await pg_conn.execute('''
                    INSERT INTO pcs (pc_id, ip_address, name, os_info, cpu_info, gpu_info,
                                    ram_total, disks_info, devices_info, is_online, last_online, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                    ON CONFLICT (pc_id) DO NOTHING
                ''',
                    row[0],  # pc_id
                    row[1] if len(row) > 1 else None,  # ip_address
                    row[2] if len(row) > 2 else None,  # name
                    row[3] if len(row) > 3 else None,  # os_info
                    row[4] if len(row) > 4 else None,  # cpu_info
                    row[5] if len(row) > 5 else None,  # gpu_info
                    row[6] if len(row) > 6 else None,  # ram_total
                    row[7] if len(row) > 7 else None,  # disks_info
                    row[8] if len(row) > 8 else None,  # devices_info
                    bool(row[9]) if len(row) > 9 else False,  # is_online
                    parse_datetime(row[10]) if len(row) > 10 else None,  # last_online
                    parse_datetime(row[11]) if len(row) > 11 else None  # created_at
                )
                count += 1
            except Exception as e:
                print(f"  ⚠️ Failed to migrate PC {row[0]}: {e}")
        print(f"  ✅ Migrated {count} PCs")
    except Exception as e:
        print(f"  ⚠️ No pcs table or error: {e}")
    
    print("Migrating logs...")
    try:
        cursor = await sqlite_conn.execute('SELECT * FROM logs ORDER BY id')
        rows = await cursor.fetchall()
        count = 0
        batch = []
        for row in rows:
            batch.append((
                row[1] if len(row) > 1 else None,  # user_id
                row[2] if len(row) > 2 else None,  # pc_id
                row[3] if len(row) > 3 else None,  # action
                row[4] if len(row) > 4 else None,  # details
                parse_datetime(row[5]) if len(row) > 5 else None  # timestamp
            ))
            count += 1
            
            if len(batch) >= 1000:
                await pg_conn.executemany('''
                    INSERT INTO logs (user_id, pc_id, action, details, timestamp)
                    VALUES ($1, $2, $3, $4, $5)
                ''', batch)
                batch = []
        
        if batch:
            await pg_conn.executemany('''
                INSERT INTO logs (user_id, pc_id, action, details, timestamp)
                VALUES ($1, $2, $3, $4, $5)
            ''', batch)
        
        print(f"  ✅ Migrated {count} logs")
    except Exception as e:
        print(f"  ⚠️ No logs table or error: {e}")
    
    print("Migrating settings...")
    try:
        cursor = await sqlite_conn.execute('SELECT * FROM settings')
        rows = await cursor.fetchall()
        count = 0
        for row in rows:
            try:
                await pg_conn.execute('''
                    INSERT INTO settings (key, value)
                    VALUES ($1, $2)
                    ON CONFLICT (key) DO NOTHING
                ''', row[0], row[1])
                count += 1
            except Exception as e:
                print(f"  ⚠️ Failed to migrate setting {row[0]}: {e}")
        print(f"  ✅ Migrated {count} settings")
    except Exception as e:
        print(f"  ⚠️ No settings table or error: {e}")
    
    await sqlite_conn.close()
    await pg_conn.close()
    
    print("\n" + "=" * 50)
    print("✅ Migration completed successfully!")
    print("=" * 50)
    print("\nYou can now start the bot with the new database.")
    print("The old SQLite database has been preserved as backup.")
    
    return True


if __name__ == "__main__":
    asyncio.run(migrate())
