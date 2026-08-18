# modules/base_module.py
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class BaseModule(ABC):
    """所有模块的基类"""

    def __init__(self, model_factory):
        self.model_factory = model_factory

    @abstractmethod
    async def process(
            self,
            input_data: Dict[str, Any],
            context: Any,
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """处理输入数据"""
        pass