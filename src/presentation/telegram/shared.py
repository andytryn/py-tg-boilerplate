from typing import Any, cast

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


def callback_message(query: CallbackQuery) -> Message | None:
    message = query.message
    if message is None or not hasattr(message, "edit_text"):
        return None
    return cast(Message, message)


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
    await message.edit_text(text, reply_markup=reply_markup, parse_mode=parse_mode)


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
