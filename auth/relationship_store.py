# auth/relationship_store.py
"""好友关系存储，基于 JSON 文件。
AI_deepseek 作为特殊用户，自动成为所有人的好友。
"""
import json
from pathlib import Path

from auth.user_store import AI_USER_EMAIL

RELATIONSHIPS_FILE = Path("./data/relationships.json")


def _ensure_file() -> None:
    RELATIONSHIPS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not RELATIONSHIPS_FILE.exists():
        RELATIONSHIPS_FILE.write_text("{}", encoding="utf-8")


def _load() -> dict:
    _ensure_file()
    try:
        return json.loads(RELATIONSHIPS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save(data: dict) -> None:
    _ensure_file()
    RELATIONSHIPS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_ai_as_friend(email: str) -> tuple[bool, str]:
    """将 AI_deepseek 添加为好友（私聊通道）。"""
    email = email.strip().lower()
    data = _load()
    data.setdefault(email, {})
    data[email].setdefault("friends", [])
    if AI_USER_EMAIL not in data[email]["friends"]:
        data[email]["friends"].append(AI_USER_EMAIL)
    # 反向：AI 也"拥有"这个用户
    data.setdefault(AI_USER_EMAIL, {})
    data[AI_USER_EMAIL].setdefault("friends", [])
    if email not in data[AI_USER_EMAIL]["friends"]:
        data[AI_USER_EMAIL]["friends"].append(email)
    _save(data)
    return True, f"已添加 {AI_USER_EMAIL} 为好友"


def send_friend_request(from_email: str, to_email: str) -> tuple[bool, str]:
    """发送好友请求。"""
    from_email = from_email.strip().lower()
    to_email = to_email.strip().lower()

    if from_email == to_email:
        return False, "不能添加自己为好友"

    # 不能给 AI 发请求（AI 是系统账号，通过"添加 AI 为好友"按钮添加）
    if to_email == AI_USER_EMAIL:
        return False, '请使用"添加 AI 为好友"按钮'

    data = _load()

    # 检查是否已经是好友
    friends_of = data.get(from_email, {}).get("friends", [])
    if to_email in friends_of:
        return False, f"{to_email} 已经是你的好友"

    # 检查是否有待处理的请求
    requests_sent = data.get(from_email, {}).get("requests_sent", [])
    if to_email in requests_sent:
        return False, "请求已发送，等待对方同意"

    requests_received = data.get(from_email, {}).get("requests_received", [])
    if to_email in requests_received:
        return False, f"{to_email} 已经向你发送了请求，请同意"

    # 发送请求
    data.setdefault(from_email, {})
    data[from_email].setdefault("requests_sent", [])
    data[from_email]["requests_sent"].append(to_email)

    data.setdefault(to_email, {})
    data[to_email].setdefault("requests_received", [])
    data[to_email]["requests_received"].append(from_email)

    _save(data)
    return True, f"已向 {to_email} 发送好友请求"


def accept_friend_request(from_email: str, to_email: str) -> tuple[bool, str]:
    """同意好友请求。from_email 是发起请求的人，to_email 是接收者。"""
    from_email = from_email.strip().lower()
    to_email = to_email.strip().lower()

    data = _load()

    # 移除请求
    if from_email in data.get(to_email, {}).get("requests_received", []):
        data[to_email]["requests_received"].remove(from_email)
    if to_email in data.get(from_email, {}).get("requests_sent", []):
        data[from_email]["requests_sent"].remove(to_email)

    # 添加为好友
    data.setdefault(from_email, {})
    data[from_email].setdefault("friends", [])
    if to_email not in data[from_email]["friends"]:
        data[from_email]["friends"].append(to_email)

    data.setdefault(to_email, {})
    data[to_email].setdefault("friends", [])
    if from_email not in data[to_email]["friends"]:
        data[to_email]["friends"].append(from_email)

    _save(data)
    return True, f"已添加 {to_email} 为好友"


def reject_friend_request(from_email: str, to_email: str) -> tuple[bool, str]:
    """拒绝好友请求。"""
    from_email = from_email.strip().lower()
    to_email = to_email.strip().lower()

    data = _load()

    if from_email in data.get(to_email, {}).get("requests_received", []):
        data[to_email]["requests_received"].remove(from_email)
    if to_email in data.get(from_email, {}).get("requests_sent", []):
        data[from_email]["requests_sent"].remove(to_email)

    _save(data)
    return True, "已拒绝"


def remove_friend(email: str, friend_email: str) -> tuple[bool, str]:
    """删除好友。"""
    email = email.strip().lower()
    friend_email = friend_email.strip().lower()

    data = _load()

    if friend_email in data.get(email, {}).get("friends", []):
        data[email]["friends"].remove(friend_email)
    if email in data.get(friend_email, {}).get("friends", []):
        data[friend_email]["friends"].remove(email)

    _save(data)
    return True, f"已删除好友 {friend_email}"


def get_friends(email: str) -> list:
    """获取好友列表（AI_deepseek 自动出现在列表中）。"""
    email = email.strip().lower()
    data = _load()
    friends = list(data.get(email, {}).get("friends", []))
    # 确保 AI 始终在好友列表里
    if AI_USER_EMAIL not in friends:
        friends.insert(0, AI_USER_EMAIL)
    return friends


def get_received_requests(email: str) -> list:
    """获取收到的好友请求。"""
    email = email.strip().lower()
    data = _load()
    return data.get(email, {}).get("requests_received", [])


def get_sent_requests(email: str) -> list:
    """获取已发送的好友请求。"""
    email = email.strip().lower()
    data = _load()
    return data.get(email, {}).get("requests_sent", [])
