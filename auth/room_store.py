# auth/room_store.py
"""房间/群组存储，基于 JSON 文件。
房间类型：
- private: 私聊（两个用户）
- group: 群聊（多人，可包含 AI）
"""
import json
import uuid
import time
from pathlib import Path

from auth.user_store import AI_USER_EMAIL, AI_USER_DISPLAY_NAME

ROOMS_FILE = Path("./data/rooms.json")

# AI 机器人标识（与 user_store 统一）
AI_BOT_EMAIL = AI_USER_EMAIL
AI_BOT_NAME = AI_USER_DISPLAY_NAME


def _ensure_file() -> None:
    ROOMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not ROOMS_FILE.exists():
        ROOMS_FILE.write_text("{}", encoding="utf-8")


def _load() -> dict:
    _ensure_file()
    try:
        return json.loads(ROOMS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save(data: dict) -> None:
    _ensure_file()
    ROOMS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def create_private_room(user_a: str, user_b: str) -> str | None:
    """创建私聊房间。如果已存在则返回已有房间 ID。"""
    user_a = user_a.strip().lower()
    user_b = user_b.strip().lower()

    data = _load()

    # 检查是否已存在私聊
    for rid, room in data.items():
        if (
            room["type"] == "private"
            and set(room["members"]) == {user_a, user_b}
        ):
            return rid

    # 创建新房间
    room_id = str(uuid.uuid4())
    data[room_id] = {
        "id": room_id,
        "type": "private",
        "name": f"{user_a.split('@')[0]} 和 {user_b.split('@')[0]} 的对话",
        "members": [user_a, user_b],
        "has_ai_bot": False,
        "created_at": time.time(),
        "messages": [],
    }
    _save(data)
    return room_id


def create_group_room(
    creator: str,
    member_emails: list[str],
    name: str = "",
    include_ai: bool = False,
) -> str:
    """创建群聊房间。"""
    creator = creator.strip().lower()
    members = list({m.strip().lower() for m in member_emails})  # 去重
    if creator not in members:
        members.append(creator)
    if include_ai and AI_BOT_EMAIL not in members:
        members.append(AI_BOT_EMAIL)

    room_id = str(uuid.uuid4())
    data = _load()
    data[room_id] = {
        "id": room_id,
        "type": "group",
        "name": name or f"{creator.split('@')[0]} 的群聊",
        "members": members,
        "has_ai_bot": include_ai,
        "created_at": time.time(),
        "messages": [],
    }
    _save(data)
    return room_id


def get_room(room_id: str) -> dict | None:
    """获取房间信息。"""
    data = _load()
    return data.get(room_id)


def get_user_rooms(email: str) -> list:
    """获取用户所在的所有房间。"""
    email = email.strip().lower()
    data = _load()
    rooms = []
    for rid, room in data.items():
        if email in room["members"]:
            rooms.append(room)
    # 按创建时间倒序
    rooms.sort(key=lambda r: r["created_at"], reverse=True)
    return rooms


def add_member(room_id: str, email: str) -> bool:
    """向房间添加成员。"""
    email = email.strip().lower()
    data = _load()
    room = data.get(room_id)
    if not room:
        return False
    if email not in room["members"]:
        room["members"].append(email)
        _save(data)
    return True


def remove_member(room_id: str, email: str) -> bool:
    """从房间移除成员。"""
    email = email.strip().lower()
    data = _load()
    room = data.get(room_id)
    if not room:
        return False
    if email in room["members"]:
        room["members"].remove(email)
        _save(data)
    return True


def add_message(
    room_id: str,
    sender: str,
    content: str,
    mentioned: list[str] | None = None,
    is_ai_response: bool = False,
) -> dict | None:
    """向房间添加一条消息。"""
    sender = sender.strip().lower()
    data = _load()
    room = data.get(room_id)
    if not room:
        return None

    message = {
        "id": str(uuid.uuid4()),
        "room_id": room_id,
        "sender": sender,
        "sender_name": sender,
        "content": content,
        "mentioned": mentioned or [],
        "is_ai_response": is_ai_response,
        "timestamp": time.time(),
    }

    if is_ai_response:
        message["sender_name"] = AI_BOT_NAME
        message["sender"] = AI_BOT_EMAIL

    room["messages"].append(message)
    _save(data)
    return message


def get_messages(room_id: str, limit: int = 200) -> list:
    """获取房间消息历史。"""
    data = _load()
    room = data.get(room_id)
    if not room:
        return []
    return room["messages"][-limit:]


def delete_room(room_id: str) -> bool:
    """删除房间。"""
    data = _load()
    if room_id in data:
        del data[room_id]
        _save(data)
        return True
    return False


def get_unread_count(room_id: str, user_email: str) -> int:
    """获取用户在某房间的未读消息数。
    基于 session_state 中记录的"已读位置"（最后读到的消息索引）。
    """
    return _get_unread_count_from_state(room_id, user_email)


def mark_room_read(room_id: str, user_email: str) -> None:
    """标记房间为已读（更新已读位置到最新消息）。"""
    data = _load()
    room = data.get(room_id)
    if not room:
        return
    total = len(room["messages"])
    # 用模块级全局字典暂存已读位置（跨请求保持）
    key = f"{user_email}:{room_id}"
    _READ_POSITIONS[key] = total


# 模块级已读位置缓存（{user_email:room_id: msg_count}）
_READ_POSITIONS: dict = {}


def _get_unread_count_from_state(room_id: str, user_email: str) -> int:
    """从内存缓存获取未读数。"""
    data = _load()
    room = data.get(room_id)
    if not room:
        return 0
    total = len(room["messages"])
    key = f"{user_email}:{room_id}"
    last_read = _READ_POSITIONS.get(key, 0)
    return max(0, total - last_read)


def rename_room(room_id: str, new_name: str) -> bool:
    """重命名房间。"""
    data = _load()
    room = data.get(room_id)
    if not room:
        return False
    room["name"] = new_name
    _save(data)
    return True
