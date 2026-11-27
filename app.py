import streamlit as st
from sunny import reply, new_state

st.set_page_config(page_title="Sunny Shoes Support", page_icon="👟")
st.title("👟 Sunny Shoes Support")
st.caption("Ask me about delivery, returns, or your order!")

# 📝 The notepad that survives
if "state" not in st.session_state:
    st.session_state.state = new_state()
state = st.session_state.state

# 🖼️ Show the chat so far
for m in state["messages"]:
    if isinstance(m, dict) and m.get("role") in ["user", "assistant"] and m.get("content"):
        avatar = "🧑" if m["role"] == "user" else "🌞"
        with st.chat_message(m["role"], avatar=avatar):
            st.write(m["content"])

# ⌨️ The typing box
question = st.chat_input("Type your message...")
if question:
    with st.chat_message("user", avatar="🧑"):
        st.write(question)
    with st.chat_message("assistant", avatar="🌞"):
        with st.spinner("Sunny is thinking..."):
            answer = reply(question, state)
        st.write(answer)

if state["handed_off"]:
    st.info("🙋 A team member has been notified and will contact you soon.")

# 🔄 Start over button
if st.sidebar.button("🔄 New chat"):
    st.session_state.state = new_state()
    st.rerun()
