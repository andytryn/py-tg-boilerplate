import os

from dotenv import load_dotenv

load_dotenv()


def required_string(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def positive_integer(name: str) -> int:
    value = int(required_string(name))
    if value <= 0:
        raise RuntimeError(f"{name} must be a positive safe integer.")
    return value


class Env:
    def __init__(self) -> None:
        self.bot_token = required_string("BOT_TOKEN")
        self.database_path = os.environ.get("DATABASE_PATH", "").strip() or "./data/bot.sqlite"
        self.super_admin_telegram_id = positive_integer("TELEGRAM_SUPERADMIN_ID")


env = Env()
