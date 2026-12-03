import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DOCUMIND_DATA_DIR", BASE_DIR / "data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.getenv("DOCUMIND_DB_PATH", DATA_DIR / "documind.sqlite3"))
MAX_UPLOAD_BYTES = int(os.getenv("DOCUMIND_MAX_UPLOAD_BYTES", 20 * 1024 * 1024))
MAX_EXTRACTED_CHARS = int(os.getenv("DOCUMIND_MAX_EXTRACTED_CHARS", 1_500_000))
MAX_ARCHIVE_UNPACKED = 80 * 1024 * 1024
MAX_ARCHIVE_FILES = 2500
MAX_DOCUMENTS = int(os.getenv("DOCUMIND_MAX_DOCUMENTS", 100))
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "35"))
