# 主引擎，协调各个模块
from typing import Dict, Any, Optional, List
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json

from config.settings import settings
from core.session_manager import SessionManager
from core.model_factory import ModelFactory
from modules.text_module import TextModule
from modules.vision_module import VisionModule
from modules.audio_module import AudioModule
from modules.file_module import FileModule
from processors.input_processor import InputProcessor
from processors.output_processor import OutputProcessor
from storage.cache_manager import CacheManager
from utils.logger import get_logger
from utils.decorators import retry, timeout, track_performance

logger = get_logger(__name__)


class MultiModalEngine:
    """多模态AI引擎 - 核心协调器"""

    def __init__(self):
        self.session_manager = SessionManager()
        self.model_factory = ModelFactory()
        self.cache_manager = CacheManager()
        self.executor = ThreadPoolExecutor(max_workers=10)

        # 初始化各模块
        self.text_module = TextModule(self.model_factory)
        self.vision_module = VisionModule(self.model_factory)
        self.audio_module = AudioModule(self.model_factory)
        self.file_module = FileModule(self.model_factory)

        # 处理器
        self.input_processor = InputProcessor()
        self.output_processor = OutputProcessor()

        # 模块注册表（插件化）
        self.modules = {
            "text": self.text_module,
            "vision": self.vision_module,
            "audio": self.audio_module,
            "file": self.file_module
        }

        # 任务队列
        self.task_queue = asyncio.Queue()
        self.worker_tasks = []

    async def start(self):
        """启动引擎"""
        await self.session_manager.start()
        # 启动工作协程
        for _ in range(5):
            task = asyncio.create_task(self._process_queue())
            self.worker_tasks.append(task)
        logger.info("多模态引擎启动完成")

    async def process_request(
            self,
            user_id: str,
            session_id: Optional[str],
            input_data: Dict[str, Any],
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        处理多模态请求

        Args:
            user_id: 用户ID
            session_id: 会话ID（如果为None则创建新会话）
            input_data: 输入数据 {
                "text": "用户文本",
                "image": base64或文件路径,
                "audio": base64或文件路径,
                "file": base64或文件路径,
                "modality": ["text", "vision"]  # 指定使用哪些模态
            }
            options: 额外选项

        Returns:
            {
                "session_id": str,
                "response": str,
                "modality_used": List[str],
                "metadata": Dict,
                "token_usage": Dict
            }
        """
        # 1. 获取或创建会话
        if not session_id:
            session_id = await self.session_manager.create_session(
                user_id,
                metadata={"init_data": input_data.get("metadata", {})}
            )

        context = self.session_manager.get_session(session_id)
        if not context:
            raise ValueError(f"会话不存在: {session_id}")

        # 2. 输入预处理
        processed_input = await self.input_processor.process(
            input_data,
            context=context
        )

        # 3. 检查缓存
        cache_key = self._generate_cache_key(processed_input)
        cached_response = await self.cache_manager.get(cache_key)
        if cached_response:
            logger.info(f"缓存命中: {cache_key}")
            return cached_response

        # 4. 路由到对应的模块
        modalities = input_data.get("modality", ["text"])
        results = {}

        for modality in modalities:
            if modality in self.modules:
                result = await self.modules[modality].process(
                    processed_input,
                    context=context,
                    options=options
                )
                results[modality] = result

        # 5. 多模态融合
        fused_response = await self._fuse_responses(results, context)

        # 6. 输出后处理
        final_response = await self.output_processor.process(
            fused_response,
            context=context
        )

        # 7. 更新会话
        context.add_message("user", processed_input.get("text", ""))
        context.add_message("assistant", final_response["response"])
        await self.session_manager.update_session(session_id, context)

        # 8. 缓存响应
        final_response["session_id"] = session_id
        await self.cache_manager.set(cache_key, final_response)

        # 9. 记录指标
        self._log_metrics(final_response, context)

        return final_response

    async def _fuse_responses(
            self,
            results: Dict[str, Any],
            context: Any
    ) -> Dict[str, Any]:
        """多模态响应融合"""
        if not results:
            return {
                "response": "",
                "images": [],
                "metadata": {},
                "modality_used": [],
                "token_usage": {},
            }

        # 单模态：统一输出 "response" 键（模块返回的是 "text" 键）
        if len(results) == 1:
            result = next(iter(results.values()))
            images = [result["image"]] if result.get("image") else []
            return {
                "response": result.get("text", ""),
                "images": images,
                "metadata": result.get("metadata", {}),
                "modality_used": list(results.keys()),
                "token_usage": result.get("token_usage", {}),
            }

        # 多模态融合
        fused_text = []
        fused_images = []
        fused_metadata = {}

        for modality, result in results.items():
            if result.get("text"):
                fused_text.append(f"[{modality}] {result['text']}")
            if result.get("image"):
                fused_images.append(result["image"])
            fused_metadata[modality] = result.get("metadata", {})

        return {
            "response": "\n\n".join(fused_text),
            "images": fused_images,
            "metadata": fused_metadata,
            "modality_used": list(results.keys()),
            "token_usage": self._aggregate_token_usage(results)
        }

    async def _process_queue(self):
        """后台任务处理队列"""
        while True:
            try:
                request = await self.task_queue.get()
                await self.process_request(**request)
                self.task_queue.task_done()
            except Exception as e:
                logger.error(f"处理队列任务出错: {e}")
                await asyncio.sleep(1)

    def _generate_cache_key(self, input_data: Dict) -> str:
        """生成缓存键"""
        key_data = {
            "text": input_data.get("text", ""),
            "modality": input_data.get("modality", ["text"]),
            "model": settings.DEFAULT_MODEL
        }
        key_str = json.dumps(key_data, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def _aggregate_token_usage(self, results: Dict) -> Dict:
        """汇总token使用"""
        total = {"prompt_tokens": 0, "completion_tokens": 0, "total": 0}
        for result in results.values():
            usage = result.get("token_usage", {})
            total["prompt_tokens"] += usage.get("prompt_tokens", 0)
            total["completion_tokens"] += usage.get("completion_tokens", 0)
            total["total"] += usage.get("total", 0)
        return total

    def _log_metrics(self, response: Dict, context: Any):
        """记录监控指标"""
        session_id = getattr(context, "session_id", "unknown") if context else "unknown"
        logger.info(
            f"处理完成 - Session: {session_id}, "
            f"Tokens: {response.get('token_usage', {})}, "
            f"Modalities: {response.get('modality_used', [])}"
        )

    async def shutdown(self):
        """优雅关闭"""
        for task in self.worker_tasks:
            task.cancel()
        await asyncio.gather(*self.worker_tasks, return_exceptions=True)
        self.executor.shutdown(wait=True)
        logger.info("引擎已关闭")