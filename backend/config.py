import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# LLM settings (Groq)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY missing from .env")

CHAT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
# tool-routing model; defaults to CHAT_MODEL but can be a cheaper model
ROUTER_MODEL = os.getenv("GROQ_ROUTER_MODEL", CHAT_MODEL)


def get_groq_keys():
    """Return the primary key plus any numbered extra keys.

    Groq limits are per key/model, so adding GROQ_API_KEY_2, GROQ_API_KEY_3
    lets the agent rotate requests and stay under the request limits.
    """
    keys = []
    primary = os.getenv("GROQ_API_KEY", "")
    if primary:
        keys.append(primary)
    for index in range(2, 11):
        value = os.getenv(f"GROQ_API_KEY_{index}", "")
        if value and value not in keys:
            keys.append(value)
    return keys

# optional shared secret; when set, every API call must send it
API_TOKEN = os.getenv("API_TOKEN", "")

CHROMA_DIR = os.getenv("CHROMA_DIR", str(ROOT / "chroma_db"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(ROOT / "data" / "uploads")))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))

# chunking and retrieval settings
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "250"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
RETRIEVE_CANDIDATES = int(os.getenv("RETRIEVE_CANDIDATES", "20"))
RERANK_TOP_N = int(os.getenv("RERANK_TOP_N", "5"))

# persistent conversation memory
MEMORY_DB = Path(os.getenv("MEMORY_DB", str(ROOT / "data" / "memory.sqlite")))

# tool keys
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# LangSmith tracing
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY", "")
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "rag-knowledge-assistant")
LANGSMITH_ENDPOINT = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
if LANGSMITH_API_KEY:
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = LANGSMITH_API_KEY
    os.environ["LANGSMITH_PROJECT"] = LANGSMITH_PROJECT
    os.environ["LANGSMITH_ENDPOINT"] = LANGSMITH_ENDPOINT
    # older LangChain versions read the LANGCHAIN_ names instead
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = LANGSMITH_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = LANGSMITH_PROJECT
    os.environ["LANGCHAIN_ENDPOINT"] = LANGSMITH_ENDPOINT

# Langfuse tracing
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")


def langsmith_enabled():
    return bool(LANGSMITH_API_KEY)


def langfuse_enabled():
    return bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)
