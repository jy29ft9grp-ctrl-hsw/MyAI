# services/chat_service.py
from typing import Dict, Any, Optional
import asyncio
from core.engine import MultiModalEngine


class ChatService:
    """对话服务层"""

    def __init__(self):
        self.engine = None

    async def get_engine(self) -> MultiModalEngine:
        """延迟初始化引擎"""
        if self.engine is None:
            self.engine = MultiModalEngine()
            await self.engine.start()
        return self.engine

    async def process_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求"""
        engine = await self.get_engine()
        return await engine.process_request(**request_data)

    async def stream_response(self, user_id: str, session_id: str, message: str):
        """流式响应"""
        # 简化实现：返回单个响应
        engine = await self.get_engine()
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
        engine = await self.get_engine()
        context = engine.session_manager.get_session(session_id)
        if not context:
            return []
        return context.conversation_history[-limit:]

    async def end_session(self, user_id: str, session_id: str):
        """结束会话"""
        engine = await self.get_engine()
        await engine.session_manager.end_session(session_id)