import contextlib
import re
import time
from typing import Any, cast

from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.types import CallbackQuery, Message

from src.application.user_service import UserService
from src.domain.user import Language, UserStatus
from src.presentation.telegram.i18n import t
from src.presentation.telegram.notifications import (
    notify_user,
    notify_verification_reviewers,
    role_notification_message,
)
from src.presentation.telegram.telegram_formatting import (
    escape_html,
    format_aligned_account_rows,
)

__all__ = [
    "callback_message",
    "edit_callback_message",
    "escape_html",
    "format_aligned_account_rows",
    "is_private_callback",
    "is_private_message",
    "language_for_callback",
    "language_for_message",
    "notify_user",
    "notify_verification_reviewers",
    "role_notification_message",
    "status_message",
]


_EDIT_FLOOD_UNTIL: dict[int, float] = {}
_FLOOD_RETRY_PATTERN = re.compile(r"retry(?: in)?\s+(\d+)\s+seconds", re.IGNORECASE)


def _flood_retry_seconds(error: Exception) -> int:
    retry_after = getattr(error, "retry_after", None)
    if isinstance(retry_after, int):
        return retry_after
    match = _FLOOD_RETRY_PATTERN.search(str(error))
    return int(match.group(1)) if match else 60


def _remember_edit_flood(chat_id: int | None, error: Exception) -> None:
    if chat_id is not None:
        _EDIT_FLOOD_UNTIL[chat_id] = time.monotonic() + _flood_retry_seconds(error)


def _edit_flood_active(chat_id: int | None) -> bool:
    if chat_id is None:
        return False
    deadline = _EDIT_FLOOD_UNTIL.get(chat_id)
    if deadline is None:
        return False
    if time.monotonic() < deadline:
        return True
    _EDIT_FLOOD_UNTIL.pop(chat_id, None)
    return False


def callback_message(query: CallbackQuery) -> Message | None:
    message = query.message
    if message is None or not hasattr(message, "edit_text"):
        return None
    return cast(Message, message)


def _is_flood_error(error: Exception) -> bool:
    description = str(error).lower()
    return (
        isinstance(error, TelegramRetryAfter)
        or "flood control" in description
        or "too many requests" in description
    )


async def _replace_callback_message(
    message: Message,
    text: str,
    reply_markup: Any = None,
    parse_mode: str | None = None,
) -> None:
    await message.answer(text, reply_markup=reply_markup, parse_mode=parse_mode)
    with contextlib.suppress(Exception):
        await message.delete()


async def edit_callback_message(
    query: CallbackQuery,
    text: str,
    reply_markup: Any = None,
    parse_mode: str | None = None,
) -> None:
    message = callback_message(query)
    if message is None:
        await query.answer()
        return
    chat_id = getattr(getattr(message, "chat", None), "id", None)
    if _edit_flood_active(chat_id):
        await _replace_callback_message(message, text, reply_markup, parse_mode)
        return
    try:
        await message.edit_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    except TelegramBadRequest as error:
        if "message is not modified" in str(error).lower():
            return
        if _is_flood_error(error):
            _remember_edit_flood(chat_id, error)
            await _replace_callback_message(message, text, reply_markup, parse_mode)
            return
        raise
    except TelegramRetryAfter as error:
        _remember_edit_flood(chat_id, error)
        await _replace_callback_message(message, text, reply_markup, parse_mode)


def is_private_callback(query: CallbackQuery) -> bool:
    message = query.message
    return message is not None and message.chat.type == "private"


def is_private_message(message: Message) -> bool:
    return message.chat.type == "private"


def language_for_callback(query: CallbackQuery, users: UserService) -> Language:
    return users.get_language(query.from_user.id) if query.from_user is not None else "id"


def language_for_message(message: Message, users: UserService) -> Language:
    return users.get_language(message.from_user.id) if message.from_user is not None else "id"


def status_message(status: UserStatus | None, language: Language = "id") -> str:
    if status == "pending":
        return t(language, "statusPendingMessage")
    if status == "rejected":
        return t(language, "statusRejectedMessage")
    if status == "blocked":
        return t(language, "statusBlockedMessage")
    if status == "verified":
        return t(language, "statusVerifiedMessage")
    return t(language, "start")
