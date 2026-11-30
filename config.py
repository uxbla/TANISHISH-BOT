
import os

BOT_TOKEN = os.getenv("8758321832:AAHfx0K2qRFNb1I5_hzmgSgwbLJOO6oY_Pc", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_IDS", "").split(",")
    if value.strip().isdigit()
}

FREE_DAILY_LIMIT = int(os.getenv("FREE_DAILY_LIMIT", "15"))
PREMIUM_DAILY_LIMIT = int(os.getenv("PREMIUM_DAILY_LIMIT", "200"))
DATABASE_PATH = os.getenv("DATABASE_PATH", "telegram_ai.db")
