# 模型工厂，支持模型切换
from typing import Dict, Any, Optional, Type
from abc import ABC, abstractmethod
from enum import Enum
import openai
from anthropic import Anthropic
import asyncio

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class ModelType(str, Enum):
    TEXT = "text"
    VISION = "vision"
    EMBEDDING = "embedding"
    AUDIO = "audio"


class BaseModel(ABC):
    """模型基类"""

    @abstractmethod
    async def generate(self, **kwargs) -> Any:
        pass

    @abstractmethod
    def get_token_count(self, text: str) -> int:
        pass


class OpenAIModel(BaseModel):
    """OpenAI模型实现"""

    def __init__(self, model_name: str, model_type: ModelType):
        self.model_name = model_name
        self.model_type = model_type
        client_kwargs = {
            "api_key": settings.OPENAI_API_KEY,
            "timeout": 60.0,
        }
        # 兼容 DeepSeek 等代理：仅在配置了 base_url 时传入
        if settings.OPENAI_BASE_URL:
            client_kwargs["base_url"] = settings.OPENAI_BASE_URL
        self.client = openai.AsyncOpenAI(**client_kwargs)

    async def generate(self, **kwargs) -> Dict:
        """生成响应"""
        try:
            if self.model_type == ModelType.VISION:
                response = await self.client.chat.completions.create(
                    model=self.model_name,
                    **kwargs
                )
            elif self.model_type == ModelType.AUDIO:
                response = await self.client.audio.transcriptions.create(
                    model=self.model_name,
                    **kwargs
                )
            else:
                response = await self.client.chat.completions.create(
                    model=self.model_name,
                    **kwargs
                )

            return {
                "success": True,
                "data": response,
                "token_usage": response.usage.__dict__ if hasattr(response, 'usage') else {}
            }
        except openai.APIError as e:
            logger.error(f"OpenAI API错误: {e}")
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error(f"未知错误: {e}")
            return {"success": False, "error": str(e)}

    def get_token_count(self, text: str) -> int:
        """获取token数量"""
        try:
            import tiktoken
            encoding = tiktoken.encoding_for_model(self.model_name)
            return len(encoding.encode(text))
        except:
            # 简单估算
            return len(text) // 4


class LocalModel(BaseModel):
    """本地模型（Ollama）"""

    def __init__(self, model_name: str, model_type: ModelType):
        self.model_name = model_name
        self.model_type = model_type
        self.base_url = "http://localhost:11434/api"

    async def generate(self, **kwargs) -> Dict:
        """调用本地模型"""
        import aiohttp
        async with aiohttp.ClientSession() as session:
            # 构造请求
            payload = {
                "model": self.model_name,
                **kwargs
            }

            try:
                async with session.post(
                        f"{self.base_url}/generate",
                        json=payload,
                        timeout=120
                ) as response:
                    result = await response.json()
                    return {
                        "success": True,
                        "data": result,
                        "token_usage": {"total": 0}  # 本地模型不统计token
                    }
            except Exception as e:
                logger.error(f"本地模型调用失败: {e}")
                return {"success": False, "error": str(e)}

    def get_token_count(self, text: str) -> int:
        # 本地模型使用简单估算
        return len(text) // 4


class ModelFactory:
    """模型工厂 - 负责创建和管理模型实例"""

    def __init__(self):
        self._models = {}
        self._cache = {}

    def get_model(
            self,
            model_type: ModelType,
            provider: Optional[str] = None,
            model_name: Optional[str] = None
    ) -> BaseModel:
        """获取或创建模型实例"""
        # 确定模型名称
        if not model_name:
            model_name = self._get_default_model(model_type)

        if not provider:
            provider = settings.MODEL_PROVIDER.value

        cache_key = f"{provider}:{model_name}:{model_type.value}"

        if cache_key not in self._models:
            if provider == "openai":
                self._models[cache_key] = OpenAIModel(model_name, model_type)
            elif provider == "local":
                self._models[cache_key] = LocalModel(model_name, model_type)
            else:
                raise ValueError(f"不支持的提供商: {provider}")

        return self._models[cache_key]

    def _get_default_model(self, model_type: ModelType) -> str:
        """获取默认模型"""
        if model_type == ModelType.TEXT:
            return settings.DEFAULT_MODEL
        elif model_type == ModelType.VISION:
            return settings.VISION_MODEL
        elif model_type == ModelType.EMBEDDING:
            return settings.EMBEDDING_MODEL
        elif model_type == ModelType.AUDIO:
            return settings.AUDIO_MODEL
        return settings.DEFAULT_MODEL