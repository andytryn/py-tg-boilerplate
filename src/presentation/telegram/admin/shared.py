from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import Language, UserStatus
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard

PAGE_SIZE = 5


def language_for(query: CallbackQuery, users: UserService) -> Language:
    return users.get_language(query.from_user.id) if query.from_user is not None else "id"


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
