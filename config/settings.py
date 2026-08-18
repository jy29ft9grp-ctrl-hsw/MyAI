from typing import Optional, List
from enum import Enum

from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelProvider(str, Enum):
    OPENAI = "openai"
    AZURE = "azure"
    ANTHROPIC = "anthropic"
    LOCAL = "local"


class Settings(BaseSettings):
    # 基础配置
    APP_NAME: str = "MultiModalAI Pro"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"  # development/staging/production

    # OpenAI / 兼容代理（如 DeepSeek）
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None

    # 模型配置
    MODEL_PROVIDER: ModelProvider = ModelProvider.OPENAI
    DEFAULT_MODEL: str = "deepseek-v4-pro"
    VISION_MODEL: str = "deepseek-v4-pro"
    EMBEDDING_MODEL: str = "text-embedding-3-large"
    AUDIO_MODEL: str = "whisper-1"

    # API密钥（支持多个提供商）
    AZURE_OPENAI_KEY: Optional[str] = None
    AZURE_OPENAI_ENDPOINT: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None

    # 本地模型（Ollama/LLaMA）
    LOCAL_MODEL_PATH: Optional[str] = None
    LOCAL_MODEL_NAME: str = "llama3.2-vision:latest"

    # 数据库配置
    REDIS_URL: str = "redis://localhost:6379"
    VECTOR_DB_PATH: str = "./data/vector_store"
    CONVERSATION_DB_URL: str = "sqlite:///./data/conversations.db"

    # 缓存配置
    CACHE_TTL: int = 3600  # 秒
    CACHE_MAX_SIZE: int = 1000

    # API限流
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_PERIOD: int = 60  # 秒

    # 文件上传
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_FILE_TYPES: List[str] = [
        "image/jpeg", "image/png", "image/gif",
        "application/pdf", "application/msword",
        "audio/mpeg", "audio/wav"
    ]
    UPLOAD_DIR: str = "./uploads"

    # 安全配置
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION: int = 86400  # 24小时

    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "./logs/app.log"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
