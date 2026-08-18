# processors/output_processor.py
from typing import Dict, Any
from utils.logger import get_logger

logger = get_logger(__name__)


class OutputProcessor:
    """输出后处理器"""

    async def process(self, response: Dict[str, Any], context: Any) -> Dict[str, Any]:
        """后处理输出数据"""
        try:
            processed = response.copy()

            # 1. 提取文本
            text = processed.get("response", "")

            # 2. 清理输出
            text = text.strip()

            # 3. 限制长度
            if len(text) > 10000:
                text = text[:10000] + "..."

            processed["response"] = text

            # 4. 添加处理标记
            processed["_processed"] = True

            return processed

        except Exception as e:
            logger.error(f"输出后处理失败: {e}")
            return response