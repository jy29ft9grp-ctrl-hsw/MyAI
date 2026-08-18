# 会话管理，多用户、上下文
import uuid
from typing import Dict, Optional, List
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import asyncio
from redis import Redis
import json
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SessionContext:
    """会话上下文"""
    session_id: str
    user_id: str
    created_at: datetime
    last_active: datetime
    conversation_history: List[Dict] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)
    token_usage: Dict[str, int] = field(default_factory=lambda: {"total": 0})
    is_active: bool = True

    def add_message(self, role: str, content: str, **kwargs):
        """添加消息到历史"""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            **kwargs
        }
        self.conversation_history.append(message)
        self.last_active = datetime.now()

        # 历史长度限制（防止溢出）
        MAX_HISTORY = 50
        if len(self.conversation_history) > MAX_HISTORY:
            self.conversation_history = self.conversation_history[-MAX_HISTORY:]


class SessionManager:
    """会话管理器 - 支持分布式"""

    def __init__(self, redis_client: Optional[Redis] = None):
        self.redis_client = redis_client
        self._local_cache: Dict[str, SessionContext] = {}
        self._max_inactive_time = timedelta(hours=2)
        self._cleanup_task = None

    async def start(self):
        """启动后台清理任务"""
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def _cleanup_loop(self):
        """定期清理过期会话"""
        while True:
            await asyncio.sleep(300)  # 每5分钟
            await self.cleanup_expired()

    async def create_session(self, user_id: str, metadata: Optional[Dict] = None) -> str:
        """创建新会话"""
        session_id = str(uuid.uuid4())
        context = SessionContext(
            session_id=session_id,
            user_id=user_id,
            created_at=datetime.now(),
            last_active=datetime.now(),
            metadata=metadata or {}
        )

        # 存储到缓存
        self._local_cache[session_id] = context

        # 如果使用Redis，同步存储
        if self.redis_client:
            await self._store_to_redis(context)

        logger.info(f"创建会话: {session_id} for user {user_id}")
        return session_id

    def get_session(self, session_id: str) -> Optional[SessionContext]:
        """获取会话（同步版本，仅从本地缓存获取）"""
        context = self._local_cache.get(session_id)
        if context and context.is_active:
            context.last_active = datetime.now()
            return context
        return None

    async def get_session_async(self, session_id: str) -> Optional[SessionContext]:
        """获取会话（异步版本，若本地未命中则从 Redis 恢复）"""
        # 先从本地缓存获取
        context = self._local_cache.get(session_id)
        if context and context.is_active:
            context.last_active = datetime.now()
            return context

        # 如果启用Redis，从Redis恢复
        if self.redis_client:
            context = await self._load_from_redis(session_id)
            if context:
                self._local_cache[session_id] = context
                return context

        return None

    async def update_session(self, session_id: str, context: SessionContext):
        """更新会话"""
        context.last_active = datetime.now()
        self._local_cache[session_id] = context

        if self.redis_client:
            await self._store_to_redis(context)

    async def end_session(self, session_id: str):
        """结束会话"""
        context = self._local_cache.get(session_id)
        if context:
            context.is_active = False
            self._local_cache.pop(session_id, None)

            if self.redis_client:
                await self.redis_client.delete(f"session:{session_id}")

            logger.info(f"会话结束: {session_id}")

    async def cleanup_expired(self):
        """清理过期会话"""
        now = datetime.now()
        expired = []

        for session_id, context in self._local_cache.items():
            if now - context.last_active > self._max_inactive_time:
                expired.append(session_id)

        for session_id in expired:
            await self.end_session(session_id)

        if expired:
            logger.info(f"清理了 {len(expired)} 个过期会话")

    async def _store_to_redis(self, context: SessionContext):
        """存储到Redis（单次 JSON 编码）"""
        key = f"session:{context.session_id}"
        data = {
            "session_id": context.session_id,
            "user_id": context.user_id,
            "created_at": context.created_at.isoformat(),
            "last_active": context.last_active.isoformat(),
            "conversation_history": context.conversation_history,
            "metadata": context.metadata,
            "token_usage": context.token_usage,
            "is_active": context.is_active
        }
        await self.redis_client.setex(
            key,
            int(self._max_inactive_time.total_seconds()),
            json.dumps(data, ensure_ascii=False)
        )

    async def _load_from_redis(self, session_id: str) -> Optional[SessionContext]:
        """从Redis加载（async）"""
        if not self.redis_client:
            return None

        key = f"session:{session_id}"
        # 兼容同步/异步 redis 客户端
        data = self.redis_client.get(key)
        if asyncio.iscoroutine(data):
            data = await data
        if not data:
            return None

        data = json.loads(data)
        context = SessionContext(
            session_id=data["session_id"],
            user_id=data["user_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            last_active=datetime.fromisoformat(data["last_active"]),
            conversation_history=data["conversation_history"],
            metadata=data["metadata"],
            token_usage=data["token_usage"],
            is_active=data["is_active"]
        )
        return context