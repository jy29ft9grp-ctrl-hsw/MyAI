# services/chat_service.py
from typing import Dict, Any, Optional
import asyncio
from core.engine import MultiModalEngine
from utils.logger import get_logger

logger = get_logger(__name__)


# 模块级单例引擎，避免每个请求都重新创建并启动引擎
_engine_instance: Optional[MultiModalEngine] = None
_engine_lock = asyncio.Lock()


async def get_engine() -> MultiModalEngine:
    """获取全局共享的 MultiModalEngine 单例"""
    global _engine_instance
    if _engine_instance is None:
        async with _engine_lock:
            if _engine_instance is None:
                engine = MultiModalEngine()
                await engine.start()
                _engine_instance = engine
                logger.info("MultiModalEngine 单例已初始化")
    return _engine_instance


async def shutdown_engine():
    """关闭引擎（应用退出时调用）"""
    global _engine_instance
    if _engine_instance is not None:
        await _engine_instance.shutdown()
        _engine_instance = None


class ChatService:
    """对话服务层"""

    async def process_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求"""
        engine = await get_engine()
        return await engine.process_request(**request_data)

    async def stream_response(self, user_id: str, session_id: str, message: str):
        """流式响应"""
        engine = await get_engine()
        response = await engine.process_request(
            user_id=user_id,
            session_id=session_id,
            input_data={"text": message, "modality": ["text"]}
        )
        yield {
            "text": response["response"],
            "finished": True
        }

    async def get_history(self, user_id: str, session_id: str, limit: int):
        """获取会话历史"""
        engine = await get_engine()
        context = engine.session_manager.get_session(session_id)
        if not context:
            return []
        return context.conversation_history[-limit:]

    async def end_session(self, user_id: str, session_id: str):
        """结束会话"""
        engine = await get_engine()
        await engine.session_manager.end_session(session_id)
