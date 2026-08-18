# app.py - Streamlit 入口：登录/注册门 + 导航
import streamlit as st

from auth.user_store import verify_user, register_user
from services.chat_service import get_engine
from utils.async_runner import run_async

st.set_page_config(
    page_title="MultiModal AI",
    page_icon="🤖",
    layout="wide",
)

# 初始化登录状态
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_email = None

# 应用启动时预初始化引擎（避免第一次发消息时等待引擎启动）
if "engine_initialized" not in st.session_state:
    st.session_state.engine_initialized = False
if not st.session_state.engine_initialized:
    try:
        run_async(get_engine())
        st.session_state.engine_initialized = True
    except Exception:
        pass  # 初始化失败也不阻塞登录页


def show_login_page() -> None:
    """登录 / 注册页"""
    st.title("🤖 MultiModal AI")
    st.caption("邮箱密码登录后即可开始对话")

    tab_login, tab_register = st.tabs(["登录", "注册"])

    with tab_login:
        with st.form("login_form", clear_on_submit=False):
            email = st.text_input("邮箱", key="login_email")
            password = st.text_input("密码", type="password", key="login_pwd")
            submitted = st.form_submit_button("登录", use_container_width=True)
            if submitted:
                if verify_user(email, password):
                    st.session_state.logged_in = True
                    st.session_state.user_email = email.strip().lower()
                    st.rerun()
                else:
                    st.error("邮箱或密码错误")

    with tab_register:
        with st.form("register_form", clear_on_submit=False):
            email = st.text_input("邮箱", key="reg_email")
            password = st.text_input("密码", type="password", key="reg_pwd")
            password2 = st.text_input("确认密码", type="password", key="reg_pwd2")
            submitted = st.form_submit_button("注册", use_container_width=True)
            if submitted:
                if password != password2:
                    st.error("两次输入的密码不一致")
                else:
                    ok, msg = register_user(email, password)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)


# 主控流
if st.session_state.logged_in:
    pages = [
        st.Page("pages/chats.py", title="Chats", icon="💬"),
        st.Page("pages/friends.py", title="好友", icon="👥"),
    ]
    nav = st.navigation(pages)
    nav.run()
else:
    show_login_page()
