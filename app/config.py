import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
MODE = os.getenv("CENTAUR_MODE", "live")
CENTAUR_API_BASE = os.getenv("CENTAUR_API_BASE", "https://api.centaur.io")
CENTAUR_API_KEY = os.getenv("CENTAUR_API_KEY", "")
CENTAUR_AUTH_HEADER = os.getenv("CENTAUR_AUTH_HEADER", "Authorization")
CENTAUR_AUTH_PREFIX = os.getenv("CENTAUR_AUTH_PREFIX", "Bearer ")
DB_PATH = os.getenv("DB_PATH", "secondopinion.db")
CACHE_SECONDS = int(os.getenv("CACHE_SECONDS", "60"))
AUTO_COOLDOWN_SECONDS = int(os.getenv("AUTO_COOLDOWN_SECONDS", "600"))
TRADER_URL = os.getenv("TRADER_URL", "")