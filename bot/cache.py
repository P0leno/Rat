import json
import asyncio
from typing import Optional, Any, List
import redis.asyncio as aioredis
from .config import REDIS_HOST, REDIS_PORT, REDIS_DB, REDIS_PASSWORD


class RedisCache:
    _instance: Optional['RedisCache'] = None
    _redis: Optional[aioredis.Redis] = None
    _lock = asyncio.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    async def init(cls) -> 'RedisCache':
        async with cls._lock:
            if cls._redis is None:
                cls._redis = await aioredis.from_url(
                    f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}",
                    password=REDIS_PASSWORD,
                    encoding="utf-8",
                    decode_responses=True,
                    max_connections=50,
                    socket_timeout=5,
                    socket_connect_timeout=5,
                    retry_on_timeout=True
                )
        return cls()

    @classmethod
    async def close(cls):
        if cls._redis:
            await cls._redis.close()
            cls._redis = None

    @classmethod
    def get_redis(cls) -> aioredis.Redis:
        if cls._redis is None:
            raise RuntimeError("Redis not initialized. Call RedisCache.init() first.")
        return cls._redis

    async def get(self, key: str) -> Optional[str]:
        try:
            return await self._redis.get(key)
        except Exception:
            return None

    async def get_json(self, key: str) -> Optional[Any]:
        try:
            data = await self._redis.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception:
            return None

    async def set(self, key: str, value: str, ttl: int = 300) -> bool:
        try:
            await self._redis.setex(key, ttl, value)
            return True
        except Exception:
            return False

    async def set_json(self, key: str, value: Any, ttl: int = 300) -> bool:
        try:
            await self._redis.setex(key, ttl, json.dumps(value))
            return True
        except Exception:
            return False

    async def delete(self, key: str) -> bool:
        try:
            await self._redis.delete(key)
            return True
        except Exception:
            return False

    async def delete_pattern(self, pattern: str) -> int:
        try:
            cursor = 0
            deleted = 0
            while True:
                cursor, keys = await self._redis.scan(cursor, match=pattern, count=100)
                if keys:
                    deleted += await self._redis.delete(*keys)
                if cursor == 0:
                    break
            return deleted
        except Exception:
            return 0

    async def exists(self, key: str) -> bool:
        try:
            return await self._redis.exists(key) > 0
        except Exception:
            return False

    async def incr(self, key: str, ttl: int = None) -> int:
        try:
            result = await self._redis.incr(key)
            if ttl and result == 1:
                await self._redis.expire(key, ttl)
            return result
        except Exception:
            return 0

    async def get_many(self, keys: List[str]) -> List[Optional[str]]:
        try:
            if not keys:
                return []
            return await self._redis.mget(keys)
        except Exception:
            return [None] * len(keys)

    async def set_many(self, mapping: dict, ttl: int = 300) -> bool:
        try:
            pipe = self._redis.pipeline()
            for key, value in mapping.items():
                pipe.setex(key, ttl, value if isinstance(value, str) else json.dumps(value))
            await pipe.execute()
            return True
        except Exception:
            return False

    async def sadd(self, key: str, *values) -> int:
        try:
            return await self._redis.sadd(key, *values)
        except Exception:
            return 0

    async def smembers(self, key: str) -> set:
        try:
            return await self._redis.smembers(key)
        except Exception:
            return set()

    async def srem(self, key: str, *values) -> int:
        try:
            return await self._redis.srem(key, *values)
        except Exception:
            return 0

    async def sismember(self, key: str, value: str) -> bool:
        try:
            return await self._redis.sismember(key, value)
        except Exception:
            return False

    async def hset(self, key: str, field: str, value: str) -> bool:
        try:
            await self._redis.hset(key, field, value)
            return True
        except Exception:
            return False

    async def hget(self, key: str, field: str) -> Optional[str]:
        try:
            return await self._redis.hget(key, field)
        except Exception:
            return None

    async def hgetall(self, key: str) -> dict:
        try:
            return await self._redis.hgetall(key)
        except Exception:
            return {}

    async def hdel(self, key: str, *fields) -> int:
        try:
            return await self._redis.hdel(key, *fields)
        except Exception:
            return 0

    async def expire(self, key: str, ttl: int) -> bool:
        try:
            return await self._redis.expire(key, ttl)
        except Exception:
            return False

    async def ttl(self, key: str) -> int:
        try:
            return await self._redis.ttl(key)
        except Exception:
            return -1


cache: Optional[RedisCache] = None


async def get_cache() -> RedisCache:
    global cache
    if cache is None:
        cache = await RedisCache.init()
    return cache
