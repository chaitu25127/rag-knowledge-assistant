import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")

VECTOR_URL = os.getenv("UPSTASH_VECTOR_REST_URL", "").rstrip("/")
VECTOR_TOKEN = os.getenv("UPSTASH_VECTOR_REST_TOKEN", "")

API_TOKEN = os.getenv("API_TOKEN", "")

EMBED_MODEL = os.getenv("COHERE_EMBED_MODEL", "embed-english-v3.0")
RERANK_MODEL = os.getenv("COHERE_RERANK_MODEL", "rerank-v3.5")
CHAT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "4"))
TOP_K = int(os.getenv("TOP_K", "5"))


def missing():
    keys = {
        "GROQ_API_KEY": GROQ_API_KEY,
        "COHERE_API_KEY": COHERE_API_KEY,
        "UPSTASH_VECTOR_REST_URL": VECTOR_URL,
        "UPSTASH_VECTOR_REST_TOKEN": VECTOR_TOKEN,
    }
    return [name for name, value in keys.items() if not value]
