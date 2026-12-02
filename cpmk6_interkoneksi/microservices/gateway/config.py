"""Konfigurasi API Gateway ElektroMart (Port 8080)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "")
if not INTERNAL_API_KEY or INTERNAL_API_KEY.startswith("GANTI_"):
    raise RuntimeError(
        "INTERNAL_API_KEY belum diatur. Isi INTERNAL_API_KEY di file .env."
    )

IDENTITY_SERVICE_URL = os.getenv("IDENTITY_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://127.0.0.1:8003").rstrip("/")
HTTP_TIMEOUT_SECONDS = float(os.getenv("HTTP_TIMEOUT_SECONDS", "5.0"))
# Timeout Gateway lebih longgar daripada service internal agar respons 503/504 dari downstream tidak terpotong.
GATEWAY_TIMEOUT_SECONDS = float(
    os.getenv("GATEWAY_TIMEOUT_SECONDS", str(HTTP_TIMEOUT_SECONDS + 3.0))
)
