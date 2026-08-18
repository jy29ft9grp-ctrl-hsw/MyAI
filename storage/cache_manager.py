# storage/cache_manager.py
import json
from typing import Any, Optional
from datetime import datetime, timedelta
from collections import OrderedDict
import hashlib


class CacheManager:
    """简单内存缓存管理器"""

    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        self._cache = OrderedDict()
        self._max_size = max_size
        self._ttl = ttl  # 秒

    def _get_key(self, key: str) -> str:
        """生成缓存键"""
        if len(key) > 100:
            return hashlib.md5(key.encode()).hexdigest()
        return key

    async def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        key = self._get_key(key)
        if key not in self._cache:
            return None

        value, timestamp = self._cache[key]
        if datetime.now() - timestamp > timedelta(seconds=self._ttl):
            del self._cache[key]
            return None

        # 移到末尾（LRU）
        self._cache.move_to_end(key)
        return value

    async def set(self, key: str, value: Any) -> None:
        """设置缓存"""
        key = self._get_key(key)

        # 如果缓存已满，删除最早的
        if len(self._cache) >= self._max_size:
            self._cache.popitem(last=False)

        self._cache[key] = (value, datetime.now())

    async def delete(self, key: str) -> None:
        """删除缓存"""
        key = self._get_key(key)
        if key in self._cache:
            del self._cache[key]

    async def clear(self) -> None:
        """清空缓存"""
        self._cache.clear()