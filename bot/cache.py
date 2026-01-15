import json
import asyncio
import time
import re
from typing import Optional, Any, List, Dict, Set

# Remove Redis imports
# from config import REDIS_HOST, REDIS_PORT, REDIS_DB, REDIS_PASSWORD


class MemoryCache:
    _instance: Optional['MemoryCache'] = None
    _lock = asyncio.Lock()

    def __init__(self):
        self._data: Dict[str, Any] = {}
        self._exipry: Dict[str, float] = {}
        self._sets: Dict[str, Set[str]] = {}
        self._hashes: Dict[str, Dict[str, str]] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    async def init(cls) -> 'MemoryCache':
        # No async init needed for memory cache, but keeping interface
        return cls()

    @classmethod
    async def close(cls):
        if cls._instance:
            cls._instance._data.clear()
            cls._instance._exipry.clear()

    def _is_expired(self, key: str) -> bool:
        if key in self._exipry:
            if time.time() > self._exipry[key]:
                self._delete_internal(key)
                return True
        return False

    def _delete_internal(self, key: str):
        self._data.pop(key, None)
        self._exipry.pop(key, None)
        self._sets.pop(key, None)
        self._hashes.pop(key, None)

    async def get(self, key: str) -> Optional[str]:
        if self._is_expired(key):
            return None
        return self._data.get(key)

    async def get_json(self, key: str) -> Optional[Any]:
        val = await self.get(key)
        if val:
            try:
                return json.loads(val)
            except:
                pass
        return None

    async def set(self, key: str, value: str, ttl: int = 300) -> bool:
        self._data[key] = value
        if ttl:
            self._exipry[key] = time.time() + ttl
        elif key in self._exipry:
            del self._exipry[key]
        return True

    async def set_json(self, key: str, value: Any, ttl: int = 300) -> bool:
        return await self.set(key, json.dumps(value, default=str), ttl)

    async def delete(self, key: str) -> bool:
        self._delete_internal(key)
        return True

    async def delete_pattern(self, pattern: str) -> int:
        # Simple glob-like conversion: * -> .*
        regex = "^" + pattern.replace("*", ".*") + "$"
        keys_to_delete = [k for k in self._data.keys() if re.match(regex, k)]
        count = 0
        for k in keys_to_delete:
            self._delete_internal(k)
            count += 1
        return count

    async def exists(self, key: str) -> bool:
        if self._is_expired(key):
            return False
        return key in self._data

    # Helper for sets (if used)
    async def sadd(self, key: str, *values) -> int:
        if self._is_expired(key):
             pass # Expired set is empty
        if key not in self._sets:
            self._sets[key] = set()
        count = 0
        for v in values:
            if v not in self._sets[key]:
                self._sets[key].add(v)
                count += 1
        return count
    
    # ... implement other methods if strictly needed, but for now this covers main DB usage ...


cache: Optional[MemoryCache] = None


async def get_cache() -> MemoryCache:
    global cache
    if cache is None:
        cache = MemoryCache()
    return cache
