# modules/text_module.py
from typing import Dict, Any, Optional
from modules.base_module import BaseModule
from core.model_factory import ModelType
from utils.logger import get_logger
from utils.decorators import retry, timeout

logger = get_logger(__name__)


class TextModule(BaseModule):
    """文本对话模块"""

    async def process(
            self,
            input_data: Dict[str, Any],
            context: Any,
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """处理文本输入"""
        try:
            # 获取用户消息
            user_message = input_data.get("text", "")
            if not user_message:
                return {"text": "没有输入文本", "error": "empty_text"}

            # 获取对话历史
            history = context.conversation_history if context else []

            # 构建消息列表
            messages = []
            # 添加系统提示（如果有）
            if options and options.get("system_prompt"):
                messages.append({
                    "role": "system",
                    "content": options["system_prompt"]
                })

            # 添加历史消息（保留最近10轮）
            for msg in history[-20:]:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })

            # 添加当前用户消息
            messages.append({
                "role": "user",
                "content": user_message
            })

            # 获取模型
            model = self.model_factory.get_model(ModelType.TEXT)

            # 调用模型
            response = await model.generate(
                messages=messages,
                max_tokens=options.get("max_tokens", 500) if options else 500,
                temperature=options.get("temperature", 0.7) if options else 0.7
            )

            if not response.get("success"):
                return {
                    "text": f"模型调用失败: {response.get('error', '未知错误')}",
                    "error": response.get("error"),
                    "success": False
                }

            return {
                "text": response["data"].choices[0].message.content,
                "token_usage": response.get("token_usage", {}),
                "success": True
            }

        except Exception as e:
            logger.error(f"文本处理异常: {e}", exc_info=True)
            return {
                "text": f"处理出错: {str(e)}",
                "error": str(e),
                "success": False
            }