from src.domain.user import Language
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard


def settings_menu_callbacks(
    access: dict[str, bool],
) -> list[str]:
    callbacks: list[str] = []
    if access.get("settings") and access.get("timezone"):
        callbacks.append("settings:timezone")
    if access.get("settings") and access.get("language"):
        callbacks.append("settings:language")
    if access.get("settings") and access.get("admin"):
        callbacks.append("settings:admin")
    if access.get("settings"):
        callbacks.append("menu:home")
    return callbacks


def admin_settings_keyboard(
    language: Language,
    access: dict[str, bool],
) -> InlineKeyboard:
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


def language_keyboard(language: Language) -> InlineKeyboard:
    return (
        InlineKeyboard()
        .text("🇮🇩 Bahasa Indonesia", "language:set:id")
        .row()
        .text("🇬🇧 English", "language:set:en")
        .row()
        .text(t(language, "back"), "settings:open")
        .text(t(language, "home"), "menu:home")
    )


def time_zone_keyboard(current: str, language: Language) -> InlineKeyboard:
    return (
        InlineKeyboard()
        .text(
            "✅ Asia/Jakarta" if current == "Asia/Jakarta" else "Asia/Jakarta",
            "timezone:set:Asia/Jakarta",
        )
        .text("✅ UTC" if current == "UTC" else "UTC", "timezone:set:UTC")
        .row()
        .text(
            "✅ Asia/Singapore" if current == "Asia/Singapore" else "Asia/Singapore",
            "timezone:set:Asia/Singapore",
        )
        .text(
            "✅ Asia/Tokyo" if current == "Asia/Tokyo" else "Asia/Tokyo",
            "timezone:set:Asia/Tokyo",
        )
        .row()
        .text(t(language, "customTimeZone"), "settings:timezone:custom")
        .row()
        .text(t(language, "back"), "settings:open")
        .text(t(language, "home"), "menu:home")
    )
