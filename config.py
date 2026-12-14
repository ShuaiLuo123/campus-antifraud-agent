"""项目配置：读取 .env 和环境变量。"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
KB_DIR = DATA_DIR / "knowledge"
TEST_QUESTIONS_FILE = DATA_DIR / "test_questions.json"
EVALUATION_JSON = DATA_DIR / "evaluation_results.json"
EVALUATION_CSV = DATA_DIR / "evaluation_results.csv"


def load_env_file(path: Path | None = None) -> None:
    """极简 .env 读取器，避免额外依赖。已存在的环境变量优先。"""
    path = path or (BASE_DIR / ".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file()

LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat").strip()
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "60"))
TOP_K = int(os.getenv("TOP_K", "5"))
MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "2000"))
MAX_REPORT_LENGTH = int(os.getenv("MAX_REPORT_LENGTH", "3000"))
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "5000"))
MAX_CONTENT_LENGTH = 1024 * 1024  # 1MB，防止超大请求


def resolve_mock_mode() -> bool:
    raw = os.getenv("MOCK_MODE", "auto").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return not bool(LLM_API_KEY)


MOCK_MODE = resolve_mock_mode()
