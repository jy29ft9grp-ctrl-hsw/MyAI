# pages/friends.py - 好友管理
import streamlit as st

from auth import relationship_store, user_store
from auth.user_store import AI_USER_EMAIL
from auth.relationship_store import (
    get_friends,
    get_received_requests,
    get_sent_requests,
    send_friend_request,
    accept_friend_request,
    reject_friend_request,
    remove_friend,
    add_ai_as_friend,
)
from auth.room_store import create_private_room, AI_BOT_NAME

st.title("👥 好友")

user_email = st.session_state.get("user_email", "")
if not user_email:
    st.warning("请先登录")
    st.stop()

# 添加 AI 为好友
st.subheader("🤖 添加 AI 助手")
ai_already_friend = AI_USER_EMAIL in get_friends(user_email)
if ai_already_friend:
    st.success(f"{AI_BOT_NAME} 已是你的好友，快去 Chats 页和它聊天吧！")
else:
    if st.button(f"➕ 添加 {AI_BOT_NAME} 为好友", use_container_width=True):
        ok, msg = add_ai_as_friend(user_email)
        if ok:
            st.success(msg)
        else:
            st.error(msg)
        st.rerun()

st.divider()

# 添加好友 / 请求列表
col1, col2 = st.columns(2)

with col1:
    st.subheader("➕ 添加好友")
    with st.form("add_friend", clear_on_submit=True):
        target_email = st.text_input("对方邮箱", key="add_friend_email")
        submitted = st.form_submit_button("发送请求", use_container_width=True)
        if submitted:
            ok, msg = send_friend_request(user_email, target_email)
            if ok:
                st.success(msg)
            else:
                st.error(msg)
            st.rerun()

with col2:
    st.subheader("📥 收到的请求")
    requests = get_received_requests(user_email)
    if not requests:
        st.caption("暂无待处理的请求")
    else:
        for req_from in requests:
            cols = st.columns([3, 1, 1])
            with cols[0]:
                st.markdown(f"**{req_from}**")
            with cols[1]:
                if st.button("接受", key=f"acc_{req_from}"):
                    accept_friend_request(req_from, user_email)
                    st.success(f"已添加 {req_from} 为好友")
                    st.rerun()
            with cols[2]:
                if st.button("拒绝", key=f"rej_{req_from}"):
                    reject_friend_request(req_from, user_email)
                    st.info("已拒绝")
                    st.rerun()

# 好友列表
st.divider()
st.subheader("🤝 我的好友")
friends = get_friends(user_email)

if not friends:
    st.info("还没有好友")
else:
    for friend in friends:
        is_ai = friend == AI_USER_EMAIL
        cols = st.columns([4, 1, 1])
        with cols[0]:
            label = f"**{AI_BOT_NAME}** 🤖" if is_ai else f"**{friend}**"
            st.markdown(label)
        with cols[1]:
            if st.button("💬 私聊", key=f"chat_{friend}"):
                room_id = create_private_room(user_email, friend)
                st.session_state.current_room_id = room_id
                st.switch_page("pages/chats.py")
        if not is_ai:
            with cols[2]:
                if st.button("❌", key=f"del_{friend}"):
                    remove_friend(user_email, friend)
                    st.success(f"已删除好友 {friend}")
                    st.rerun()
