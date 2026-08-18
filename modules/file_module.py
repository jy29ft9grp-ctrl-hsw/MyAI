# modules/file_module.py
from typing import Dict, Any, Optional
import base64
import tempfile
import os

from modules.base_module import BaseModule
from utils.logger import get_logger
from utils.decorators import retry, timeout

logger = get_logger(__name__)


class FileModule(BaseModule):
    """文件处理模块"""

    async def process(
            self,
            input_data: Dict[str, Any],
            context: Any,
            options: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """处理文件输入"""
        try:
            # 获取文件数据
            file_data = input_data.get("file")
            if not file_data:
                return {"text": "没有文件输入", "error": "no_file", "success": False}

            # 解码文件
            file_content = base64.b64decode(file_data.get("content", ""))
            filename = file_data.get("filename", "unknown")
            content_type = file_data.get("content_type", "")

            # 保存临时文件
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1]) as f:
                f.write(file_content)
                temp_path = f.name

            try:
                # 提取文本内容
                extracted_text = await self._extract_text(temp_path, content_type)

                # 构建响应
                user_prompt = input_data.get("text", "请分析这个文件的内容")
                full_response = f"{user_prompt}\n\n文件内容：\n{extracted_text}"

                return {
                    "text": full_response,
                    "metadata": {
                        "filename": filename,
                        "content_type": content_type,
                        "size": len(file_content)
                    },
                    "success": True
                }
            finally:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)

        except Exception as e:
            logger.error(f"文件处理异常: {e}", exc_info=True)
            return {
                "text": f"文件处理出错: {str(e)}",
                "error": str(e),
                "success": False
            }

    async def _extract_text(self, file_path: str, content_type: str) -> str:
        """提取文件文本内容"""
        try:
            if content_type == "application/pdf" or file_path.endswith('.pdf'):
                from PyPDF2 import PdfReader
                reader = PdfReader(file_path)
                text = ""
                for page in reader.pages:
                    text += page.extract_text()
                return text[:10000]  # 限制长度

            elif content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or file_path.endswith(
                    '.docx'):
                import docx
                doc = docx.Document(file_path)
                return "\n".join([p.text for p in doc.paragraphs])[:10000]

            elif file_path.endswith('.txt'):
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()[:10000]

            else:
                return "不支持的文件格式"

        except Exception as e:
            logger.error(f"文本提取失败: {e}")
            return f"文本提取失败: {str(e)}"