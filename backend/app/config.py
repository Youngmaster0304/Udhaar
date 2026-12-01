"""Environment configuration. No secrets are hard-coded."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# SQLite by default. Point DATABASE_URL at Postgres to swap stores.
_database_url = os.getenv(
    "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'udhaar.db').as_posix()}"
)
if _database_url.startswith("postgres://"):
    _database_url = "postgresql+psycopg://" + _database_url.removeprefix("postgres://")
elif _database_url.startswith("postgresql://"):
    _database_url = "postgresql+psycopg://" + _database_url.removeprefix("postgresql://")
DATABASE_URL = _database_url

# Comma-separated frontend origins for CORS.
_cors = os.getenv(
    "FRONTEND_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
FRONTEND_ORIGINS = [origin.strip() for origin in _cors.split(",") if origin.strip()]

# mock | browser | sarvam | cloud
STT_PROVIDER = os.getenv("STT_PROVIDER", "mock")

# Sarvam AI speech-to-text (optional). Keep the key in .env only.
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
SARVAM_STT_URL = os.getenv(
    "SARVAM_STT_URL", "https://api.sarvam.ai/speech-to-text"
)
SARVAM_STT_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v4")
SARVAM_STT_MODE = os.getenv("SARVAM_STT_MODE", "transcribe")

# Sarvam text-to-speech (spoken confirmations).
SARVAM_TTS_URL = os.getenv("SARVAM_TTS_URL", "https://api.sarvam.ai/text-to-speech")
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash")
SARVAM_TTS_SPEAKER_HI = os.getenv("SARVAM_TTS_SPEAKER_HI", "ritu_hi_customer_warm")
SARVAM_TTS_SPEAKER_EN = os.getenv("SARVAM_TTS_SPEAKER_EN", "simran_en_customer")

SHOP_NAME = os.getenv("SHOP_NAME", "Chai Corner")
SHOP_NAME_HI = os.getenv("SHOP_NAME_HI", "चाय कॉर्नर")
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() in {"1", "true", "yes"}


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes", "on"}


# Automatic WhatsApp payment reminders. Default is a safe demo mode that
# records what would have been sent; set WHATSAPP_MODE=cloud for real sends.
WHATSAPP_MODE = os.getenv("WHATSAPP_MODE", "mock")  # mock | cloud | off
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v20.0")
WHATSAPP_TEMPLATE_NAME = os.getenv("WHATSAPP_TEMPLATE_NAME", "udhaar_payment_reminder")
WHATSAPP_TEMPLATE_LANG_HI = os.getenv("WHATSAPP_TEMPLATE_LANG_HI", "hi")
WHATSAPP_TEMPLATE_LANG_EN = os.getenv("WHATSAPP_TEMPLATE_LANG_EN", "en")
WHATSAPP_REMINDER_DAYS = int(os.getenv("WHATSAPP_REMINDER_DAYS", "30"))
WHATSAPP_REQUIRE_CONSENT = _flag("WHATSAPP_REQUIRE_CONSENT", "true")
WHATSAPP_AUTO_SEND = _flag("WHATSAPP_AUTO_SEND", "false")
WHATSAPP_SEND_HOUR_IST = int(os.getenv("WHATSAPP_SEND_HOUR_IST", "10"))
