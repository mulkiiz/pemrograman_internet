"""Konfigurasi aplikasi Monolitik ElektroMart."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

# Muat .env lokal jika ada, lalu .env di folder utama cpmk6_interkoneksi.
load_dotenv(BASE_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY.startswith("GANTI_"):
    raise RuntimeError(
        "SECRET_KEY belum diatur. Salin .env.example menjadi .env "
        "dan isi SECRET_KEY dengan nilai acak."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
DATABASE_URL = os.getenv(
    "MONOLITH_DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'elektromart_monolith.db').as_posix()}",
)
