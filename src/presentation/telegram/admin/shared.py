from typing import Any

from src.domain.user import Language, UserStatus
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard

PAGE_SIZE = 5


def language_for(update: Any, users: Any) -> Language:
    user = getattr(update, "effective_user", None)
    return users.get_language(user.id) if user is not None else "id"


def add_main_menu_button(keyboard: InlineKeyboard, language: Language) -> InlineKeyboard:
    return keyboard.text(t(language, "home"), "menu:home")


def status_label(status: UserStatus, language: Language) -> str:
    key = {
        "pending": "statusPending",
        "verified": "statusVerified",
        "rejected": "statusRejected",
        "blocked": "statusBlocked",
    }[status]
    return t(language, key)


def status_title(status: UserStatus, language: Language) -> str:
    key = {
        "pending": "pendingTitle",
        "verified": "activeTitle",
        "rejected": "rejectedTitle",
        "blocked": "blockedTitle",
    }[status]
    return t(language, key)
