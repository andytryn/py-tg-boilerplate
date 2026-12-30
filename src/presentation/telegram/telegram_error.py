from typing import Any

from aiogram.exceptions import TelegramAPIError, TelegramNetworkError


def safe_telegram_error_details(error: Any) -> dict[str, str]:
    if isinstance(error, (TelegramAPIError, TelegramNetworkError)):
        return {"errorName": "TelegramError"}
    if type(error) is Exception:
        return {"errorName": "Error"}
    return {"errorName": "UnknownError"}
