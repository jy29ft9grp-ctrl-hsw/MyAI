# utils/validators.py
from typing import List, Optional
from fastapi import UploadFile


async def validate_input(
        message: Optional[str],
        modality: List[str],
        image: Optional[UploadFile] = None,
        audio: Optional[UploadFile] = None,
        file: Optional[UploadFile] = None
) -> None:
    """验证输入数据"""
    message = message or ""

    # 1. 检查消息
    if not message and not image and not audio and not file:
        raise ValueError("至少需要提供消息、图片、音频或文件之一")

    # 2. 检查消息长度
    if len(message) > 10000:
        raise ValueError("消息长度不能超过10000字符")

    # 3. 检查模态类型
    allowed_modalities = ["text", "vision", "audio", "file"]
    for m in modality:
        if m not in allowed_modalities:
            raise ValueError(f"不支持的模态: {m}，支持: {allowed_modalities}")

    # 4. 验证图片
    if image:
        if not image.content_type or not image.content_type.startswith("image/"):
            raise ValueError("文件不是图片格式")
        if image.size and image.size > 20 * 1024 * 1024:  # 20MB
            raise ValueError("图片大小不能超过20MB")

    # 5. 验证音频
    if audio:
        if not audio.content_type or not audio.content_type.startswith("audio/"):
            raise ValueError("文件不是音频格式")
        if audio.size and audio.size > 50 * 1024 * 1024:  # 50MB
            raise ValueError("音频大小不能超过50MB")

    # 6. 验证文件
    if file:
        allowed_types = [
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]
        if file.content_type not in allowed_types:
            raise ValueError(f"不支持的文件类型: {file.content_type}")
        if file.size and file.size > 50 * 1024 * 1024:  # 50MB
            raise ValueError("文件大小不能超过50MB")