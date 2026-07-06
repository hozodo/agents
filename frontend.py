import streamlit as st
import requests

st.set_page_config(page_title="Enterprise RAG", layout="wide")
st.title("🏢 Enterprise RAG System")

API_URL = "http://127.0.0.1:8000/chat"

if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

q = st.chat_input("Ask enterprise knowledge base...")

if q:
    st.session_state.messages.append({"role": "user", "content": q})

    with st.chat_message("user"):
        st.markdown(q)

    res = requests.post(API_URL, json={"question": q}).json()

    answer = res["answer"]
    sources = res["sources"]

    with st.chat_message("assistant"):
        st.markdown(answer)

        with st.expander("Sources"):
            for s in sources:
                st.write(s)

    st.session_state.messages.append({"role": "assistant", "content": answer})