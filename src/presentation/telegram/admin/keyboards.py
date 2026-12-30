from typing import Any

from src.domain.user import Language
from src.presentation.telegram.admin.shared import add_main_menu_button
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard


def user_role_assignment_keyboard(
    language: Language,
    telegram_id: int,
    page: int,
    roles: list[dict[str, Any]],
    assigned_role_ids: list[int],
) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    for role in roles:
        assigned = role["id"] in assigned_role_ids
        keyboard.text(
            f"{'✅' if assigned else '➕'} {role['name']}"[:60],
            f"admin:userrole:{role['id']}:{telegram_id}:{page}",
        ).row()
    keyboard.text(t(language, "back"), f"admin:user:{telegram_id}:verified:{page}")
    return add_main_menu_button(keyboard, language)


def admin_home_keyboard(language: Language, access: dict[str, bool]) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    if access.get("users"):
        keyboard.text(t(language, "adminUsers"), "admin:users")
    if access.get("roles"):
        keyboard.row().text(t(language, "roleMenu"), "admin:roles")
    if access.get("permissions"):
        keyboard.text(t(language, "permissionMenu"), "admin:permissions")
    if access.get("bot"):
        keyboard.row().text(t(language, "botSettings"), "admin:bot")
    return (
        keyboard.row()
        .text(t(language, "back"), "settings:open")
        .text(t(language, "home"), "menu:home")
    )
