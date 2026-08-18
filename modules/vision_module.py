from typing import Dict, Any, Optional
import base64
import asyncio
from PIL import Image
import io

from core.model_factory import ModelFactory, ModelType
from modules.base_module import BaseModule
from utils.logger import get_logger
from utils.decorators import retry, timeout

logger = get_logger(__name__)


class VisionModule(BaseModule):
    """视觉理解模块 - 支持图片识别、OCR、物体检测等"""

    def __init__(self, model_factory: ModelFactory):
        super().__init__(model_factory)
        self.model = model_factory.get_model(ModelType.VISION)

        # 支持的视觉任务
        self.tasks = {
            "describe": "请详细描述这张图片",
            "ocr": "请识别图片中的所有文字",
            "analyze": "请分析图片的内容和主题",
            "compare": "请比较这些图片的异同",
        }

    @retry(max_retries=3, delay=1.0)
    @timeout(30)
    async def process(
            self,
            input_data: Dict[str, Any],
            context: Any,
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """处理视觉输入"""
        try:
            # 1. 提取图像数据
            image_data = await self._extract_image(input_data)

            # 2. 图像预处理
            processed_image = await self._preprocess_image(image_data)

            # 3. 确定视觉任务
            task = input_data.get("vision_task", "describe")
            prompt = self.tasks.get(task, self.tasks["describe"])

            # 4. 如果有文本附加，组合提示词
            user_text = input_data.get("text", "")
            if user_text:
                prompt = f"{user_text}\n\n{prompt}"

            # 5. 调用模型
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{processed_image}"
                            }
                        }
                    ]
                }
            ]

            response = await self.model.generate(
                messages=messages,
                max_tokens=options.get("max_tokens", 500) if options else 500,
                temperature=options.get("temperature", 0.7) if options else 0.7
            )

            if not response.get("success"):
                return {
                    "text": f"视觉处理失败: {response.get('error', '未知错误')}",
                    "error": response.get("error"),
                    "metadata": {"task": task}
                }

            # 6. 提取结果
            result_text = response["data"].choices[0].message.content

            # 7. 图片分析附加信息
            metadata = {
                "task": task,
                "image_processed": True,
                "dimensions": self._get_image_dimensions(processed_image)
            }

            return {
                "text": result_text,
                "metadata": metadata,
                "token_usage": response.get("token_usage", {}),
                "success": True
            }

        except Exception as e:
            logger.error(f"视觉处理异常: {e}", exc_info=True)
            return {
                "text": f"视觉处理出错: {str(e)}",
                "error": str(e),
                "success": False
            }

    async def _extract_image(self, input_data: Dict) -> str:
        """提取图像数据"""
        # 支持多种输入方式
        if "image_base64" in input_data:
            return input_data["image_base64"]

        if "image_path" in input_data:
            import aiofiles
            async with aiofiles.open(input_data["image_path"], "rb") as f:
                image_bytes = await f.read()
                return base64.b64encode(image_bytes).decode()

        if "image_url" in input_data:
            # 从URL下载图片
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(input_data["image_url"]) as resp:
                    image_bytes = await resp.read()
                    return base64.b64encode(image_bytes).decode()

        raise ValueError("未找到有效的图像输入")

    async def _preprocess_image(self, image_base64: str) -> str:
        """图像预处理"""
        try:
            # 解码并处理
            image_bytes = base64.b64decode(image_base64)
            image = Image.open(io.BytesIO(image_bytes))

            # 调整大小（避免过大）
            max_size = 2048
            if max(image.size) > max_size:
                ratio = max_size / max(image.size)
                new_size = (int(image.size[0] * ratio), int(image.size[1] * ratio))
                image = image.resize(new_size, Image.Resampling.LANCZOS)

            # 转换为JPEG
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="JPEG", quality=85)
            return base64.b64encode(buffer.getvalue()).decode()

        except Exception as e:
            logger.warning(f"图像预处理失败: {e}")
            return image_base64

    def _get_image_dimensions(self, image_base64: str) -> Dict:
        """获取图像尺寸"""
        try:
            image_bytes = base64.b64decode(image_base64)
            image = Image.open(io.BytesIO(image_bytes))
            return {"width": image.width, "height": image.height}
        except:
            return {"width": 0, "height": 0}

    async def batch_process(
        self,
        images: list,
        context: Any,
        options: Optional[Dict] = None
    ) -> list:
        """批量处理图片"""
        tasks = []
        for image_data in images:
            task = self.process(image_data, context=context, options=options)
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 处理失败的任务
        processed_results = []
        for result in results:
            if isinstance(result, Exception):
                processed_results.append({
                    "text": f"处理失败: {str(result)}",
                    "success": False
                })
            else:
                processed_results.append(result)

        return processed_results