
import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")

OWNER_ID = 8904994102

ADMIN_IDS = [
    OWNER_ID
]

AI_ENCRYPTION_KEY = os.getenv("AI_ENCRYPTION_KEY")
AI_API_URL = os.getenv(
    "AI_API_URL",
    "https://agentrouter.org/v1/chat/completions"
)

DATABASE_PATH = "storage/bot.db"
BOT_VERSION = "1.1.4"
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
ASSISTANT_SESSION = os.getenv("ASSISTANT_SESSION", "sessions/assistant")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN تنظیم نشده است!")
