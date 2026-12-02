import datetime
import html
import json
import os

import requests
import streamlit as st

st.set_page_config(
    page_title="RAG Assistant",
    layout="wide",
    initial_sidebar_state="expanded",
)


def secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return os.getenv(name, default)


API = secret("API_URL", "http://127.0.0.1:8000")
TOKEN = secret("API_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

    html, body, .stApp, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }

    #MainMenu, footer,
    [data-testid="stToolbar"], [data-testid="stDecoration"] {
        display: none !important;
    }
    header[data-testid="stHeader"] {
        background: transparent;
    }

    .stApp { background: #0b0b0f; }

    [data-testid="stMainBlockContainer"] {
        max-width: 1480px;
        padding: 1.25rem 1.5rem 1rem;
    }

    [data-testid="stSidebar"] {
        background: #0d0d11;
        border-right: 1px solid #1f1f26;
        min-width: 268px;
        max-width: 290px;
    }
    @media (min-width: 900px) {
        [data-testid="stSidebar"] {
            transform: none !important;
            margin-left: 0 !important;
            visibility: visible !important;
        }
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1rem; }

    .brand {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-weight: 600;
        font-size: 0.95rem;
        color: #f1f1f4;
        padding: 0.2rem 0.3rem 1rem;
    }
    .brand .mark {
        width: 16px;
        height: 16px;
        border-radius: 5px;
        background: linear-gradient(135deg, #7c5cff, #a78bfa);
        display: inline-block;
    }

    .sect {
        font-size: 0.66rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #6f6f7c;
        margin: 1rem 0 0.35rem 0.2rem;
    }

    .stButton button {
        width: 100%;
        justify-content: flex-start;
        text-align: left;
        background: transparent;
        border: 1px solid transparent;
        box-shadow: none;
        border-radius: 9px;
        color: #c6c6cf;
        font-size: 0.82rem;
        padding: 0.38rem 0.55rem;
    }
    .stButton button:hover {
        background: #17171e;
        border-color: #23232b;
        color: #f1f1f4;
    }
    [data-testid="stSidebar"] [data-testid="stButton"] button {
        justify-content: flex-start;
        text-align: left;
    }
    [data-testid="stSidebar"] [data-testid="stButton"] button [data-testid="stMarkdownContainer"] {
        text-align: left;
    }
    [data-testid="stSidebar"] [data-testid="stButton"] button > div {
        justify-content: flex-start;
    }
    [class*="st-key-del-"] [data-testid="stButton"] button {
        width: 24px;
        height: 24px;
        min-height: 0;
        padding: 0;
        justify-content: center;
        text-align: center;
        font-size: 0.85rem;
        color: #8a8a96;
    }
    [class*="st-key-del-"] [data-testid="stButton"] button:hover {
        color: #f1f1f4;
        background: #241a1a;
        border-color: #3a2626;
    }

    .doc-row {
        display: flex;
        justify-content: space-between;
        gap: 0.5rem;
        font-size: 0.79rem;
        color: #c2c2cb;
        padding: 0.35rem 0.5rem;
        border-radius: 8px;
        overflow: hidden;
        white-space: nowrap;
    }
    .doc-row .name { overflow: hidden; text-overflow: ellipsis; }
    .doc-row .meta { color: #63636f; font-size: 0.72rem; padding-top: 0.1rem; }

    [data-testid="stSidebar"] [data-baseweb="input"] {
        background: #14141a;
        border: 1px solid #23232b;
        border-radius: 10px;
    }
    [data-testid="stSidebar"] input {
        background: transparent;
        color: #dcdce3;
        font-size: 0.82rem;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
        background: #121218;
        border: 1px dashed #2a2a33;
        border-radius: 12px;
        padding: 0.6rem;
    }

    /* main panels */
    .st-key-chat, .st-key-rail {
        background: #101015;
        border: 1px solid #22222a;
        border-radius: 18px;
        padding: 1.15rem 1.25rem;
        min-height: calc(100vh - 3rem);
    }
    .st-key-chat {
        position: relative;
        padding-bottom: 5.5rem;
    }
    .st-key-rail { padding: 1.15rem 1.1rem; }

    .greet {
        font-size: 1.5rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: #f1f1f4;
        margin: 0.3rem 0 0.2rem;
    }
    .sub { color: #7f7f8b; font-size: 0.85rem; margin-bottom: 1.1rem; }

    .st-key-chips .stButton button {
        justify-content: center;
        text-align: center;
        border: 1px solid #2a2a33;
        background: #16161d;
        border-radius: 999px;
        color: #cfcfd6;
        font-size: 0.76rem;
        padding: 0.3rem 0.5rem;
    }
    .st-key-chips .stButton button:hover {
        border-color: #7c5cff;
        color: #ffffff;
    }

    .msg-user { display: flex; justify-content: flex-end; margin: 1.2rem 0 0.3rem; }
    .msg-user .bubble {
        background: #221c3a;
        border: 1px solid #342a55;
        color: #eae6ff;
        padding: 0.6rem 1rem;
        border-radius: 16px;
        max-width: 82%;
        line-height: 1.5;
        font-size: 0.92rem;
        white-space: pre-wrap;
    }

    .ai-tag {
        display: flex;
        align-items: center;
        gap: 0.45rem;
        font-size: 0.72rem;
        color: #8a8a96;
        margin-top: 1.1rem;
    }
    .ai-dot {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        background: #7c5cff;
        color: #fff;
        font-size: 0.55rem;
        font-weight: 600;
        display: flex;
        align-items: center;
        justify-content: center;
    }

    .stMarkdown p { line-height: 1.7; font-size: 0.93rem; color: #e6e6ea; }
    .stMarkdown { margin-bottom: 0.1rem; }
    [data-testid="InputInstructions"] { display: none; }

    .src-label {
        font-size: 0.68rem;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #6f6f7c;
        margin: 0.9rem 0 0.35rem;
    }
    .src {
        background: #14141a;
        border: 1px solid #23232c;
        border-radius: 12px;
        padding: 0.6rem 0.75rem;
        margin: 0.4rem 0;
    }
    .src-head {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.78rem;
        color: #dcdce3;
    }
    .src-num {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        background: #242432;
        color: #a9a9b8;
        font-size: 0.66rem;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }
    .src-score { margin-left: auto; color: #c8b48a; font-size: 0.72rem; }
    .src-text { color: #9a9aa6; font-size: 0.78rem; line-height: 1.55; margin: 0.45rem 0 0; }

    .st-key-composer {
        position: absolute;
        left: 1.25rem;
        right: 1.25rem;
        bottom: 1.1rem;
    }
    [data-testid="stForm"] {
        background: #15151b;
        border: 1px solid #26262f;
        border-radius: 16px;
        padding: 0.4rem 0.5rem 0.4rem 0.8rem;
        margin: 0;
    }
    [data-testid="stForm"] [data-baseweb="input"] {
        background: transparent;
        border: none;
    }
    [data-testid="stForm"] input {
        background: transparent;
        color: #e8e8ea;
        font-size: 0.9rem;
    }
    [data-testid="stForm"] input::placeholder { color: #75757f; }
    .st-key-composer [data-testid="stFormSubmitButton"] button {
        background: #7c5cff;
        border: none;
        border-radius: 10px;
        color: #ffffff;
        font-weight: 600;
        font-size: 0.8rem;
        justify-content: center;
        text-align: center;
        padding: 0.45rem 0.9rem;
    }
    .st-key-composer [data-testid="stFormSubmitButton"] button:hover {
        background: #6a4ae8;
        color: #ffffff;
    }

    .rail-h {
        font-size: 0.68rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #6f6f7c;
        margin: 0.2rem 0 0.6rem;
    }
    .rail-item {
        display: flex;
        gap: 0.5rem;
        font-size: 0.78rem;
        color: #b9b9c4;
        padding: 0.45rem 0;
        border-bottom: 1px solid #1b1b23;
        line-height: 1.45;
    }
    .rail-num { color: #5d5d6b; font-size: 0.72rem; padding-top: 0.05rem; }
    .rail-empty { color: #63636f; font-size: 0.78rem; }

    .stat {
        display: flex;
        justify-content: space-between;
        font-size: 0.78rem;
        color: #8f8f9b;
        padding: 0.35rem 0;
    }
    .stat b { color: #e6e6ea; font-weight: 500; }
    .stat b.ok { color: #3ecf8e; }
    </style>
    """,
    unsafe_allow_html=True,
)


if "messages" not in st.session_state:
    st.session_state.messages = []


def fetch_documents():
    try:
        return requests.get(f"{API}/documents", headers=HEADERS, timeout=5).json()
    except requests.RequestException:
        return None


def greeting():
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def source_cards(sources):
    cards = []
    for index, source in enumerate(sources, 1):
        label = source.get("filename") or "document"
        if source.get("page"):
            label += f" · page {source['page']}"
        score = ""
        if source.get("score") is not None:
            score = f'<span class="src-score">{source["score"]}%</span>'
        cards.append(
            f"""
            <div class="src">
              <div class="src-head">
                <span class="src-num">{index}</span>
                <span>{html.escape(label)}</span>
                {score}
              </div>
              <p class="src-text">{html.escape(source["snippet"])}</p>
            </div>
            """
        )
    return "".join(cards)


def plain_reply(prompt):
    try:
        response = requests.post(
            f"{API}/chat",
            json={"question": prompt},
            headers=HEADERS,
            timeout=300,
        )
        response.raise_for_status()
        body = response.json()
        return body.get("answer", ""), body.get("sources", [])
    except (requests.RequestException, ValueError) as error:
        return f"Request failed: {error}", []


def stream_reply(prompt, reply_slot, source_slot):
    answer = ""
    sources = []
    saw_event = False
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
                saw_event = True
                event = json.loads(line)
                if event["type"] == "sources":
                    sources = event["sources"]
                elif event["type"] == "token":
                    answer += event["token"]
                    reply_slot.markdown(answer + "▌")
                elif event["type"] == "done":
                    break
    except (requests.RequestException, ValueError):
        pass

    # Some proxies buffer or drop the NDJSON stream, so ask the plain endpoint.
    if not saw_event:
        answer, sources = plain_reply(prompt)

    reply_slot.markdown(answer or "No answer returned.")
    if sources:
        source_slot.markdown(
            '<div class="src-label">Sources</div>' + source_cards(sources),
            unsafe_allow_html=True,
        )
    return answer, sources


documents = fetch_documents()

with st.sidebar:
    st.markdown(
        '<div class="brand"><span class="mark"></span>RAG Assistant</div>',
        unsafe_allow_html=True,
    )

    if st.button("+  New chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    search = st.text_input(
        "Search",
        placeholder="Search documents",
        label_visibility="collapsed",
        key="search",
    )

    if documents is None:
        st.caption(f"API offline at {API}")
    else:
        visible = [d for d in documents if search.lower() in d["filename"].lower()]
        st.markdown(
            f'<div class="sect">Documents · {len(documents)}</div>',
            unsafe_allow_html=True,
        )
        if not visible:
            st.caption("No matches." if documents else "Nothing uploaded yet.")

        for doc in visible:
            label = doc["filename"]
            if doc["status"] != "ready":
                label += f" ({doc['status']})"
            col1, col2 = st.columns([6, 1])
            col1.markdown(
                f'<div class="doc-row"><span class="name">{html.escape(label)}</span>'
                f'<span class="meta">{doc["chunks"]}</span></div>',
                unsafe_allow_html=True,
            )
            if col2.button("×", key=f"del-{doc['doc_id']}", help="Remove document"):
                requests.delete(
                    f"{API}/documents/{doc['doc_id']}", headers=HEADERS, timeout=10
                )
                st.rerun()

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
                    timeout=300,
                )
            if response.ok:
                st.rerun()
            else:
                st.error(response.text)


chat_col, rail_col = st.columns([2.7, 1], gap="large")

with chat_col:
    with st.container(key="chat"):
        if not st.session_state.messages:
            st.markdown(f'<div class="greet">{greeting()}</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="sub">Ask anything about the documents in your workspace.</div>',
                unsafe_allow_html=True,
            )
            st.markdown('<div class="sect">Try</div>', unsafe_allow_html=True)
            with st.container(key="chips"):
                chip_cols = st.columns(4)
                chips = [
                    ("Summarize", "Summarize the document"),
                    ("Key points", "What are the key points?"),
                    ("Explain", "Explain the main topic"),
                    ("Find a detail", "Find the important details"),
                ]
                for col, (label, question) in zip(chip_cols, chips):
                    if col.button(label, key=f"chip-{label}", use_container_width=True):
                        st.session_state.messages.append(
                            {"role": "user", "content": question}
                        )
                        st.session_state.pending = question
                        st.rerun()

        for message in st.session_state.messages:
            if message["role"] == "user":
                st.markdown(
                    f'<div class="msg-user"><div class="bubble">'
                    f'{html.escape(message["content"])}</div></div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="ai-tag"><span class="ai-dot">AI</span>assistant</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(message["content"])
                if message.get("sources"):
                    st.markdown(
                        '<div class="src-label">Sources</div>'
                        + source_cards(message["sources"]),
                        unsafe_allow_html=True,
                    )

        tag_slot = st.empty()
        reply_slot = st.empty()
        source_slot = st.empty()
        with st.container(key="composer"):
            with st.form("composer", clear_on_submit=True):
                input_col, send_col = st.columns([6, 1])
                text = input_col.text_input(
                    "Ask",
                    placeholder="Ask about your documents",
                    label_visibility="collapsed",
                )
                sent = send_col.form_submit_button("Send")

        if sent and text.strip():
            st.session_state.messages.append({"role": "user", "content": text.strip()})
            st.session_state.pending = text.strip()
            st.rerun()

        pending = st.session_state.pop("pending", None)
        if pending:
            tag_slot.markdown(
                '<div class="ai-tag"><span class="ai-dot">AI</span>assistant</div>',
                unsafe_allow_html=True,
            )
            answer, sources = stream_reply(pending, reply_slot, source_slot)
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "sources": sources}
            )

with rail_col:
    with st.container(key="rail"):
        st.markdown('<div class="rail-h">Recent</div>', unsafe_allow_html=True)
        asked = [m["content"] for m in st.session_state.messages if m["role"] == "user"]
        if not asked:
            st.markdown(
                '<div class="rail-empty">Your questions will show up here.</div>',
                unsafe_allow_html=True,
            )
        for index, question in enumerate(reversed(asked[-6:]), 1):
            st.markdown(
                f'<div class="rail-item"><span class="rail-num">{index}</span>'
                f"<span>{html.escape(question[:46])}</span></div>",
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div class="rail-h" style="margin-top:1.5rem">Index</div>',
            unsafe_allow_html=True,
        )
        count = len(documents) if documents else 0
        chunks = sum(d["chunks"] for d in documents) if documents else 0
        status = "ready" if count else "empty"
        st.markdown(
            f"""
            <div class="stat"><span>Documents</span><b>{count}</b></div>
            <div class="stat"><span>Chunks</span><b>{chunks}</b></div>
            <div class="stat"><span>Status</span><b class="ok">{status}</b></div>
            """,
            unsafe_allow_html=True,
        )
