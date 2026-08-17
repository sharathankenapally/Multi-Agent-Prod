# pyrefly: ignore [missing-import]
import streamlit as st
import requests
import json
import os

st.set_page_config(page_title="Supply Chain AI", layout="wide")


# Chat UI
st.title("🛒 Supply Chain AI Assistant")

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Hello! Ask me any supply chain questions."}]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if prompt := st.chat_input("Enter query:"):
    with st.chat_message("user"):
        st.write(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
                res = requests.post(f"{backend_url}/api/chat", json={"message": prompt})
                if res.status_code == 200:
                    reply = res.json().get("response", "")
                    st.write(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})
                else:
                    st.error("API Error")
            except Exception:
                st.error("Connection failed")
