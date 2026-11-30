"""Environment configuration. No secrets are hard-coded."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# SQLite by default. Point DATABASE_URL at Postgres to swap stores.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'udhaar.db').as_posix()}")

# Comma-separated frontend origins for CORS.
_cors = os.getenv(
    "FRONTEND_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
FRONTEND_ORIGINS = [origin.strip() for origin in _cors.split(",") if origin.strip()]

# mock | browser | cloud  (cloud is a stub until a provider is configured)
STT_PROVIDER = os.getenv("STT_PROVIDER", "mock")

SHOP_NAME = os.getenv("SHOP_NAME", "Chai Corner")
SHOP_NAME_HI = os.getenv("SHOP_NAME_HI", "चाय कॉर्नर")
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() in {"1", "true", "yes"}
