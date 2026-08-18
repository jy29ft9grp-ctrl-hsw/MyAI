# auth/user_store.py
"""基于 JSON 文件的用户存储，密码使用 bcrypt 哈希。"""
import json
from pathlib import Path

import bcrypt

USERS_FILE = Path("./data/users.json")

# AI 系统用户（固定账号，无需注册）
AI_USER_EMAIL = "ai_deepseek"
AI_USER_PASSWORD = "ai_bot_2024"  # 登录密码
AI_USER_DISPLAY_NAME = "AI_deepseek"


def _ensure_file() -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not USERS_FILE.exists():
        USERS_FILE.write_text("{}", encoding="utf-8")


def _load_users() -> dict:
    _ensure_file()
    try:
        users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        users = {}

    # 确保 AI 用户存在
    if AI_USER_EMAIL not in users:
        pw_hash = bcrypt.hashpw(
            AI_USER_PASSWORD.encode("utf-8"), bcrypt.gensalt()
        )
        users[AI_USER_EMAIL] = {
            "email": AI_USER_EMAIL,
            "password": pw_hash.decode("utf-8"),
            "display_name": AI_USER_DISPLAY_NAME,
            "is_ai": True,
        }
        USERS_FILE.write_text(
            json.dumps(users, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return users


def _save_users(users: dict) -> None:
    _ensure_file()
    USERS_FILE.write_text(
        json.dumps(users, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def register_user(email: str, password: str) -> tuple[bool, str]:
    """注册新用户。返回 (是否成功, 提示信息)。"""
    email = email.strip().lower()
    if not email or not password:
        return False, "邮箱和密码不能为空"
    if len(password) < 6:
        return False, "密码至少 6 位"

    users = _load_users()
    if email in users:
        return False, "该邮箱已注册"

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    users[email] = {
        "email": email,
        "password": pw_hash.decode("utf-8"),
        "display_name": email.split("@")[0],
        "is_ai": False,
    }
    _save_users(users)
    return True, "注册成功，请切换到登录页"


def verify_user(email: str, password: str) -> bool:
    """校验邮箱密码。"""
    email = email.strip().lower()
    users = _load_users()
    user = users.get(email)
    if not user:
        return False
    return bcrypt.checkpw(
        password.encode("utf-8"),
        user["password"].encode("utf-8"),
    )


def get_user(email: str) -> dict | None:
    """获取用户信息。"""
    email = email.strip().lower()
    users = _load_users()
    return users.get(email)


def get_display_name(email: str) -> str:
    """获取用户显示名。"""
    user = get_user(email)
    if not user:
        return email
    return user.get("display_name", email.split("@")[0])
