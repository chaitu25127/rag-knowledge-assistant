"""Persistent conversation memory backed by SQLite.

Two things live in data/memory.sqlite:

1. LangGraph checkpoints, which store the agent's message history for each
   thread_id (we use the session_id as the thread_id).
2. A small chat_sessions table with the session title and timestamps for the
   sidebar in the UI.
"""

import sqlite3
import threading
import uuid
from datetime import datetime, timezone

from langgraph.checkpoint.sqlite import SqliteSaver

from backend.config import MEMORY_DB

MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)

# one connection for LangGraph checkpoints
_checkpoint_connection = sqlite3.connect(str(MEMORY_DB), check_same_thread=False)
checkpointer = SqliteSaver(_checkpoint_connection)
checkpointer.setup()

# a separate connection for the session list shown in the UI
_sessions_connection = sqlite3.connect(str(MEMORY_DB), check_same_thread=False)
_sessions_lock = threading.Lock()
_sessions_connection.execute(
    """
    CREATE TABLE IF NOT EXISTS chat_sessions (
        session_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """
)
_sessions_connection.commit()

# the agent graph and the sqlite connections are not meant to be hit from
# many threads at once in this local app
graph_lock = threading.Lock()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_session_id():
    return uuid.uuid4().hex[:12]


def session_exists(session_id):
    with _sessions_lock:
        row = _sessions_connection.execute(
            "SELECT 1 FROM chat_sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
    return row is not None


def create_session(session_id, title="New chat"):
    timestamp = now_iso()
    with _sessions_lock:
        _sessions_connection.execute(
            """
            INSERT OR IGNORE INTO chat_sessions
            (session_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, title, timestamp, timestamp),
        )
        _sessions_connection.commit()


def touch_session(session_id, first_question=None):
    """Create the session if needed and update its timestamp/title."""
    timestamp = now_iso()
    create_session(session_id)
    with _sessions_lock:
        if first_question:
            row = _sessions_connection.execute(
                "SELECT title FROM chat_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row and (row[0] == "New chat" or not row[0]):
                title = " ".join(first_question.split())[:60]
                _sessions_connection.execute(
                    "UPDATE chat_sessions SET title = ? WHERE session_id = ?",
                    (title, session_id),
                )
        _sessions_connection.execute(
            "UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?",
            (timestamp, session_id),
        )
        _sessions_connection.commit()


def ensure_session(session_id, question=None):
    if not session_exists(session_id):
        title = " ".join((question or "").split())[:60] or "New chat"
        create_session(session_id, title)
    elif question:
        touch_session(session_id, first_question=question)
    else:
        touch_session(session_id)


def list_sessions():
    with _sessions_lock:
        rows = _sessions_connection.execute(
            """
            SELECT session_id, title, created_at, updated_at
            FROM chat_sessions
            ORDER BY updated_at DESC
            """
        ).fetchall()
    return [
        {
            "session_id": row[0],
            "title": row[1],
            "created_at": row[2],
            "updated_at": row[3],
        }
        for row in rows
    ]


def delete_session_record(session_id):
    with _sessions_lock:
        _sessions_connection.execute(
            "DELETE FROM chat_sessions WHERE session_id = ?", (session_id,)
        )
        _sessions_connection.commit()


def delete_session_checkpoints(session_id):
    checkpointer.delete_thread(session_id)
