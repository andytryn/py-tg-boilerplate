from typing import Any

from aiogram.exceptions import TelegramAPIError, TelegramNetworkError


def _telegram_error_kind(error: Any) -> str | None:
    message = str(error).lower()
    if "message is not modified" in message:
        return "messageNotModified"
    if "message to edit not found" in message:
        return "messageNotFound"
    if "query is too old" in message:
        return "queryTooOld"
    if "message is too long" in message:
        return "messageTooLong"
    if "bot was blocked" in message:
        return "botBlocked"
    if "flood control exceeded" in message or "too many requests" in message:
        return "floodControl"
    return None


def safe_telegram_error_details(error: Any) -> dict[str, str]:
    if isinstance(error, (TelegramAPIError, TelegramNetworkError)):
        details = {"errorName": "TelegramError"}
        kind = _telegram_error_kind(error)
        if kind is not None:
            details["errorKind"] = kind
        return details
    if type(error) is Exception:
        return {"errorName": "Error"}
    return {"errorName": "UnknownError"}
