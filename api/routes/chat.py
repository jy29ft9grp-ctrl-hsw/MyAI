from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse, JSONResponse
from typing import Optional, List
import json
import asyncio
import base64
from datetime import datetime

from api.middleware.auth import get_current_user
from api.middleware.rate_limiter import rate_limit
from services.chat_service import ChatService
from utils.validators import validate_input
from utils.logger import get_logger

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])
logger = get_logger(__name__)


@router.post("/send")
@rate_limit(requests=100, period=60)
async def send_message(
        message: str = Form(...),
        session_id: Optional[str] = Form(None),
        modality: List[str] = Form(["text"]),
        image: Optional[UploadFile] = File(None),
        audio: Optional[UploadFile] = File(None),
        file: Optional[UploadFile] = File(None),
        user=Depends(get_current_user)
):
    """
    发送多模态消息
    """
    try:
        # 1. 验证输入
        await validate_input(message, modality, image, audio, file)

        # 2. 构建请求
        request_data = {
            "user_id": user.id,
            "session_id": session_id,
            "text": message,
            "modality": modality,
            "metadata": {
                "user": user.username,
                "timestamp": datetime.now().isoformat()
            }
        }

        # 3. 处理文件上传
        if image:
            image_data = await image.read()
            request_data["image"] = base64.b64encode(image_data).decode()

        if audio:
            audio_data = await audio.read()
            request_data["audio"] = base64.b64encode(audio_data).decode()

        if file:
            file_data = await file.read()
            request_data["file"] = {
                "content": base64.b64encode(file_data).decode(),
                "filename": file.filename,
                "content_type": file.content_type
            }

        # 4. 调用服务层
        chat_service = ChatService()
        response = await chat_service.process_request(request_data)

        return JSONResponse(content=response)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"处理消息失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="内部服务器错误")


@router.post("/stream")
async def stream_chat(
        message: str,
        session_id: Optional[str] = None,
        user=Depends(get_current_user)
):
    """
    流式对话（SSE）
    """

    async def generate():
        chat_service = ChatService()
        async for chunk in chat_service.stream_response(user.id, session_id, message):
            yield f"data: {json.dumps(chunk)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )


@router.get("/history/{session_id}")
async def get_history(
        session_id: str,
        limit: int = 50,
        user=Depends(get_current_user)
):
    """获取会话历史"""
    chat_service = ChatService()
    history = await chat_service.get_history(user.id, session_id, limit)
    return JSONResponse(content={"history": history})


@router.delete("/session/{session_id}")
async def delete_session(
        session_id: str,
        user=Depends(get_current_user)
):
    """删除会话"""
    chat_service = ChatService()
    await chat_service.end_session(user.id, session_id)
    return JSONResponse(content={"message": "会话已删除", "session_id": session_id})