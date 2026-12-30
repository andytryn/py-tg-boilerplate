from typing import Any

from telegram.error import TelegramError


def safe_telegram_error_details(error: Any) -> dict[str, str]:
    if isinstance(error, TelegramError):
        return {"errorName": "TelegramError"}
    if type(error) is Exception:
        return {"errorName": "Error"}
    return {"errorName": "UnknownError"}
