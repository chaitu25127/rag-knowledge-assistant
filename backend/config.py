import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

API_KEY = os.getenv("API_KEY")
if not API_KEY:
    raise ValueError("API_KEY missing from .env")

CHROMA_DIR = str(ROOT / "chroma_db")
