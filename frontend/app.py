import html
import json
import os

import requests
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000")
TOKEN = os.getenv("API_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}

st.set_page_config(
    page_title="RAG Assistant",
    layout="centered",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

    html, body, .stApp, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }

    #MainMenu, footer, header[data-testid="stHeader"],
    [data-testid="stToolbar"], [data-testid="stDecoration"] {
        display: none !important;
    }

    .stApp { background-color: #212121; }

    .block-container {
        max-width: 46rem;
        padding-top: 2.5rem;
        padding-bottom: 7rem;
    }

    [data-testid="stSidebar"] {
        background-color: #171717;
        border-right: 1px solid #2a2a2a;
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 0.75rem; }

    .brand {
        font-size: 0.95rem;
        font-weight: 600;
        color: #ececec;
        padding: 0.25rem 0.4rem 0.9rem;
        letter-spacing: -0.01em;
    }

    .stButton > button {
        width: auto;
        justify-content: flex-start;
        text-align: left;
        border-radius: 8px;
        border: 1px solid transparent;
        background: transparent;
        color: #c8c8c8;
        font-size: 0.85rem;
        padding: 0.4rem 0.6rem;
        box-shadow: none;
    }
    .stButton > button:hover {
        background: #242424;
        border-color: #2f2f2f;
        color: #ececec;
    }

    .doc {
        display: flex;
        justify-content: space-between;
        gap: 0.5rem;
        font-size: 0.8rem;
        color: #b4b4b4;
        padding: 0.25rem 0.4rem;
        border-radius: 6px;
        overflow: hidden;
        white-space: nowrap;
        text-overflow: ellipsis;
    }
    .doc span { color: #6e6e6e; flex-shrink: 0; }

    .welcome {
        font-size: 1.9rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: #ececec;
        text-align: center;
        margin-top: 28vh;
    }

    .msg-row {
        display: flex;
        justify-content: flex-end;
        margin: 1.5rem 0 0.4rem;
    }
    .msg-row .bubble {
        background: #2f2f2f;
        color: #ececec;
        padding: 0.7rem 1.1rem;
        border-radius: 20px;
        max-width: 85%;
        line-height: 1.55;
        font-size: 0.97rem;
        white-space: pre-wrap;
    }

    .stMarkdown p { line-height: 1.7; font-size: 0.97rem; }
    .stMarkdown { margin-bottom: 0.15rem; }

    [data-testid="stExpander"] details {
        border: none;
        background: transparent;
    }
    [data-testid="stExpander"] summary {
        font-size: 0.78rem;
        color: #8e8e8e;
        padding-left: 0;
    }
    [data-testid="stExpander"] summary:hover { color: #b4b4b4; }

    [data-testid="stBottomBlockContainer"] {
        max-width: 46rem;
        margin: 0 auto;
        padding-bottom: 1.25rem;
        background: #212121;
    }
    [data-testid="stBottom"] { background: #212121; }

    [data-testid="stChatInput"] {
        background: transparent;
        border: none;
        padding: 0;
    }
    [data-testid="stChatInput"] > div {
        background: #2f2f2f;
        border: 1px solid #3a3a3a;
        border-radius: 26px;
        padding: 0.35rem 0.4rem 0.35rem 1rem;
        transition: border-color 0.15s ease;
    }
    [data-testid="stChatInput"] > div:focus-within { border-color: #4d4d4d; }
    [data-testid="stChatInput"] textarea {
        background: transparent;
        color: #ececec;
        font-size: 0.97rem;
    }
    [data-testid="stChatInput"] textarea::placeholder { color: #8e8e8e; }
    [data-testid="stChatInput"] button { color: #ececec; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []


def documents():
    try:
        return requests.get(f"{API}/documents", headers=HEADERS, timeout=5).json()
    except requests.RequestException:
        return None


def show_sources(sources):
    if not sources:
        return
    with st.expander("Sources"):
        for source in sources:
            page = f", page {source['page']}" if source.get("page") else ""
            st.caption(f"{source['filename']}{page}: {source['snippet']}")


with st.sidebar:
    st.markdown('<div class="brand">RAG Assistant</div>', unsafe_allow_html=True)

    if st.button("+  New chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    files = documents()

    uploaded = st.file_uploader(
        "Add a document", type=["pdf", "csv", "txt"], label_visibility="collapsed"
    )
    if uploaded is not None:
        if st.button("Upload", use_container_width=True):
            with st.spinner("Uploading"):
                response = requests.post(
                    f"{API}/documents",
                    files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type)},
                    headers=HEADERS,
                    timeout=60,
                )
            if response.ok:
                st.rerun()
            else:
                st.error(response.text)

    if files is None:
        st.caption(f"API offline at {API}")
    elif not files:
        st.caption("No documents yet.")
    else:
        for doc in files:
            label = doc["filename"]
            if doc["status"] != "ready":
                label += f" ({doc['status']})"
            col1, col2 = st.columns([6, 1])
            col1.markdown(
                f'<div class="doc">{html.escape(label)}<span>{doc["chunks"]}</span></div>',
                unsafe_allow_html=True,
            )
            if col2.button("×", key=f"del-{doc['doc_id']}", help="Remove"):
                requests.delete(
                    f"{API}/documents/{doc['doc_id']}", headers=HEADERS, timeout=10
                )
                st.rerun()


prompt = st.chat_input("Message RAG Assistant")

if not st.session_state.messages and prompt is None:
    st.markdown(
        '<div class="welcome">Ask anything about your documents.</div>',
        unsafe_allow_html=True,
    )

for message in st.session_state.messages:
    if message["role"] == "user":
        st.markdown(
            f'<div class="msg-row"><div class="bubble">{html.escape(message["content"])}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(message["content"])
        show_sources(message.get("sources"))


if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.markdown(
        f'<div class="msg-row"><div class="bubble">{html.escape(prompt)}</div></div>',
        unsafe_allow_html=True,
    )

    answer = ""
    sources = []
    placeholder = st.empty()
    try:
        with requests.post(
            f"{API}/chat/stream",
            json={"question": prompt},
            headers=HEADERS,
            stream=True,
            timeout=300,
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if event["type"] == "sources":
                    sources = event["sources"]
                elif event["type"] == "token":
                    answer += event["token"]
                    placeholder.markdown(answer + "▌")
                elif event["type"] == "done":
                    break
    except requests.RequestException as error:
        answer = f"Request failed: {error}"

    placeholder.markdown(answer or "No answer returned.")
    show_sources(sources)

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "sources": sources}
    )
