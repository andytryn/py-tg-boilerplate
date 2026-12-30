from typing import Any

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
    "escape_html",
    "format_aligned_account_rows",
    "is_private_chat",
    "language_for_update",
    "notify_user",
    "notify_verification_reviewers",
    "role_notification_message",
    "status_message",
]


def is_private_chat(update: Any) -> bool:
    chat = getattr(update, "effective_chat", None)
    return chat is not None and chat.type == "private"


def language_for_update(update: Any, users: UserService) -> Language:
    user = getattr(update, "effective_user", None)
    return users.get_language(user.id) if user is not None else "id"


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
