"""Konfigurasi Identity Service (Port 8001)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent.parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY.startswith("GANTI_"):
    raise RuntimeError(
        "SECRET_KEY belum diatur. Salin .env.example menjadi .env "
        "dan isi SECRET_KEY dengan nilai acak."
    )

INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "")
if not INTERNAL_API_KEY or INTERNAL_API_KEY.startswith("GANTI_"):
    raise RuntimeError(
        "INTERNAL_API_KEY belum diatur. Isi INTERNAL_API_KEY di file .env."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
DATABASE_URL = os.getenv(
    "IDENTITY_DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'identity.db').as_posix()}",
)
CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")
HTTP_TIMEOUT_SECONDS = float(os.getenv("HTTP_TIMEOUT_SECONDS", "5.0"))
