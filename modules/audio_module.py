# modules/audio_module.py
from typing import Dict, Any, Optional
import base64
import tempfile
import os

from modules.base_module import BaseModule
from core.model_factory import ModelType
from utils.logger import get_logger
from utils.decorators import retry, timeout

logger = get_logger(__name__)


class AudioModule(BaseModule):
    """音频处理模块"""

    async def process(
            self,
            input_data: Dict[str, Any],
            context: Any,
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """处理音频输入"""
        try:
            # 获取音频数据
            audio_data = input_data.get("audio")
            if not audio_data:
                return {"text": "没有音频输入", "error": "no_audio", "success": False}

            # 解码音频
            audio_bytes = base64.b64decode(audio_data)

            # 保存为临时文件
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as f:
                f.write(audio_bytes)
                temp_path = f.name

            try:
                # 调用语音识别
                import speech_recognition as sr
                recognizer = sr.Recognizer()

                with sr.AudioFile(temp_path) as source:
                    audio = recognizer.record(source)
                    text = recognizer.recognize_google(audio, language='zh-CN')

                return {
                    "text": text,
                    "metadata": {"source": "speech_recognition"},
                    "success": True
                }
            finally:
                # 清理临时文件
                if os.path.exists(temp_path):
                    os.unlink(temp_path)

        except Exception as e:
            logger.error(f"音频处理异常: {e}", exc_info=True)
            return {
                "text": f"音频处理出错: {str(e)}",
                "error": str(e),
                "success": False
            }