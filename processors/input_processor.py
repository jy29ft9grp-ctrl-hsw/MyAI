# processors/input_processor.py
from typing import Dict, Any
from utils.logger import get_logger

logger = get_logger(__name__)


class InputProcessor:
    """输入预处理器"""

    async def process(self, input_data: Dict[str, Any], context: Any) -> Dict[str, Any]:
        """预处理输入数据"""
        try:
            processed = input_data.copy()

            # 1. 文本清洗
            if "text" in processed:
                processed["text"] = processed["text"].strip()

            # 2. 检查是否有敏感词（简单示例）
            sensitive_words = ["暴力", "色情", "赌博"]
            text = processed.get("text", "")
            for word in sensitive_words:
                if word in text:
                    logger.warning(f"检测到敏感词: {word}")
                    # 可以在这里做处理

            # 3. 添加元数据
            processed["_processed"] = True

            return processed

        except Exception as e:
            logger.error(f"输入预处理失败: {e}")
            return input_data