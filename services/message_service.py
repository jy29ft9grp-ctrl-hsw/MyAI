# services/message_service.py
"""消息处理服务：解析 @提及、判断是否触发 AI、协调消息存储。"""
import re
from typing import Optional

from auth import room_store
from auth.user_store import AI_USER_EMAIL
from services.chat_service import ChatService
from utils.async_runner import run_async
from utils.logger import get_logger

logger = get_logger(__name__)

MENTION_PATTERN = re.compile(r"@(\S+)")


def parse_mentions(content: str, room_members: list[str]) -> list[str]:
    """解析消息中的 @提及，返回被 @的邮箱列表。"""
    mentioned = []
    for match in MENTION_PATTERN.finditer(content):
        target = match.group(1).strip().lower()
        if target in room_members:
            mentioned.append(target)
            continue
        for member in room_members:
            prefix = member.split("@")[0].lower()
            if prefix == target or prefix.startswith(target):
                if member not in mentioned:
                    mentioned.append(member)
                break
    return mentioned


def should_trigger_ai(
    room: dict,
    sender: str,
    mentioned: list[str],
) -> bool:
    """判断是否触发 AI 回复。"""
    if AI_USER_EMAIL not in room["members"]:
        return False

    # @了 AI
    if AI_USER_EMAIL in mentioned:
        return True

    # 1对1 私聊（用户 + AI，只有两个成员）
    human_members = [m for m in room["members"] if m != AI_USER_EMAIL]
    if len(human_members) == 1 and room["type"] == "private":
        return True

    # 群聊包含 AI，每条消息都触发（简化逻辑）
    if room["type"] == "group":
        return True

    return False


async def _call_ai(
    user_message: str,
    room_id: str,
) -> str:
    """调用 AI 并返回回复文本。每个房间用独立 session 保持上下文。"""
    cs = ChatService()
    try:
        input_data = {
            "user_id": f"room_{room_id}",
            "session_id": f"room_{room_id}",
            "input_data": {"text": user_message, "modality": ["text"]},
        }
        resp = await cs.process_request(input_data)
        return resp.get("response", "") or "抱歉，我暂时无法回答。"
    except Exception as e:
        logger.error(f"AI 调用失败: {e}", exc_info=True)
        return f"（AI 回复出错：{e}）"


def handle_user_message(
    room_id: str,
    sender: str,
    content: str,
) -> dict:
    """处理用户发送的消息：存消息 → 判断是否触发 AI → 返回结果。"""
    room = room_store.get_room(room_id)
    if not room:
        return {"error": "房间不存在"}

    mentioned = parse_mentions(content, room["members"])

    message = room_store.add_message(
        room_id=room_id,
        sender=sender,
        content=content,
        mentioned=mentioned,
        is_ai_response=False,
    )

    result = {"message": message, "ai_reply": None}

    if should_trigger_ai(room, sender, mentioned):
        ai_reply_text = run_async(_call_ai, content, room_id)
        ai_msg = room_store.add_message(
            room_id=room_id,
            sender=AI_USER_EMAIL,
            content=ai_reply_text,
            mentioned=[sender],
            is_ai_response=True,
        )
        result["ai_reply"] = ai_msg

    return result
