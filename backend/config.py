import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY missing from .env")

# optional shared secret; when set, every API call must send it
API_TOKEN = os.getenv("API_TOKEN", "")

CHROMA_DIR = os.getenv("CHROMA_DIR", str(ROOT / "chroma_db"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(ROOT / "data" / "uploads")))

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
