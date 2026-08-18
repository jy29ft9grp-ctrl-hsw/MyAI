# pages/chats.py - 多用户聊天（局部静默刷新，类微信）
import streamlit as st

from auth import relationship_store
from auth.room_store import (
    get_user_rooms,
    get_room,
    get_messages,
    create_private_room,
    create_group_room,
    AI_BOT_EMAIL,
    AI_BOT_NAME,
    get_unread_count,
    mark_room_read,
)
from auth.user_store import AI_USER_EMAIL
from services.message_service import handle_user_message

st.title("💬 Chats")

user_email = st.session_state.get("user_email", "")

if not user_email:
    st.warning("请先登录")
    st.stop()

if "current_room_id" not in st.session_state:
    st.session_state.current_room_id = None

# 侧边栏
with st.sidebar:
    st.caption(f"👤 {user_email}")

    st.divider()

    # 新建私聊
    st.subheader("💬 新建私聊")
    friends = relationship_store.get_friends(user_email)
    if friends:
        with st.form("new_private", clear_on_submit=True):
            selected_friend = st.selectbox(
                "选择好友（含 AI）",
                friends,
                key="new_priv_sel",
                format_func=lambda x: (
                    f"{AI_BOT_NAME} 🤖" if x == AI_USER_EMAIL else x
                ),
            )
            submitted = st.form_submit_button("开始私聊", use_container_width=True)
            if submitted and selected_friend:
                rid = create_private_room(user_email, selected_friend)
                st.session_state.current_room_id = rid
                st.rerun()

    # 新建群聊
    st.subheader("👥 新建群聊")
    if len(friends) >= 1:
        with st.form("new_group", clear_on_submit=True):
            group_name = st.text_input("群名称", key="grp_name")
            human_friends = [f for f in friends if f != AI_USER_EMAIL]
            selected_members = st.multiselect(
                "选择成员", human_friends, key="grp_members"
            )
            include_ai = st.checkbox("包含 AI_deepseek", value=True, key="grp_ai")
            submitted = st.form_submit_button("创建群聊", use_container_width=True)
            if submitted:
                if not selected_members and not include_ai:
                    st.error("请至少选择一个成员或包含 AI")
                else:
                    rid = create_group_room(
                        creator=user_email,
                        member_emails=selected_members,
                        name=group_name,
                        include_ai=include_ai,
                    )
                    st.session_state.current_room_id = rid
                    st.rerun()

    st.divider()

    # 房间列表（带未读计数）—— 这个 fragment 每 2 秒静默刷新
    @st.fragment(run_every=2)
    def render_room_list():
        st.subheader("🏠 我的房间")
        user_rooms = get_user_rooms(user_email)
        if not user_rooms:
            st.caption("还没有房间，从上方创建一个吧！")
        else:
            total_unread = 0
            for room in user_rooms:
                rid = room["id"]
                is_current = rid == st.session_state.get("current_room_id")
                is_ai_room = AI_BOT_EMAIL in room["members"]
                unread = get_unread_count(rid, user_email)
                total_unread += unread

                ai_badge = " 🤖" if is_ai_room else ""
                unread_badge = f" ({unread})" if unread > 0 else ""
                label = f"{room['name']}{ai_badge}{unread_badge}"

                if st.button(
                    label,
                    key=f"room_{rid}",
                    use_container_width=True,
                    type="primary" if is_current else "secondary",
                ):
                    st.session_state.current_room_id = rid
                    mark_room_read(rid, user_email)
                    st.rerun()

            if total_unread > 0:
                st.warning(f"🔔 共 {total_unread} 条未读消息")

    render_room_list()

    st.divider()
    if st.button("退出登录", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.user_email = None
        st.session_state.current_room_id = None
        st.rerun()

# 主区域
current_id = st.session_state.get("current_room_id")
if not current_id:
    st.info("请从侧边栏选择或创建一个房间")
    st.stop()

room = get_room(current_id)
if not room:
    st.error("房间不存在")
    st.stop()

# 进入房间时标记已读
mark_room_read(current_id, user_email)

# 房间头部
is_ai_room = AI_BOT_EMAIL in room["members"]
bot_badge = " 🤖（含 AI）" if is_ai_room else ""
st.markdown(f"### {room['name']}{bot_badge}")
member_names = [
    AI_BOT_NAME if m == AI_BOT_EMAIL else m
    for m in room["members"]
]
st.caption(f"成员: {', '.join(member_names)}")


# 消息显示区域 —— 这个 fragment 每 2 秒静默刷新，新消息自动出现
@st.fragment(run_every=2)
def render_messages():
    messages = get_messages(current_id)
    # 记录上次显示的消息数，只在新消息到来时滚动
    prev_count = st.session_state.get(f"msg_count_{current_id}", 0)
    if len(messages) > prev_count:
        mark_room_read(current_id, user_email)
    st.session_state[f"msg_count_{current_id}"] = len(messages)

    for msg in messages:
        sender = msg.get("sender", "")
        content = msg.get("content", "")
        mentioned = msg.get("mentioned", [])
        is_ai = msg.get("is_ai_response", False)

        display_content = content
        for m in mentioned:
            name = AI_BOT_NAME if m == AI_BOT_EMAIL else m.split("@")[0]
            display_content = display_content.replace(f"@{m}", f"**@{name}**")

        if is_ai:
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(display_content)
        elif sender == user_email:
            with st.chat_message("user", avatar="🧑"):
                st.markdown(display_content)
        else:
            display_name = sender
            with st.chat_message("user", avatar="👤"):
                st.markdown(f"**{display_name}**: {display_content}")


render_messages()

# 输入框（不在 fragment 内，避免被刷新打断）
user_input = st.chat_input("输入消息...")
if user_input:
    with st.spinner("AI 思考中..."):
        result = handle_user_message(
            room_id=current_id,
            sender=user_email,
            content=user_input,
        )

    if "error" in result:
        st.error(result["error"])
    else:
        msg = result["message"]
        display = msg["content"]
        for m in msg.get("mentioned", []):
            name = AI_BOT_NAME if m == AI_BOT_EMAIL else m.split("@")[0]
            display = display.replace(f"@{m}", f"**@{name}**")
        with st.chat_message("user", avatar="🧑"):
            st.markdown(display)

        if result.get("ai_reply"):
            ai = result["ai_reply"]
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(ai["content"])

    mark_room_read(current_id, user_email)
    st.rerun()
